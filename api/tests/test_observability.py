"""Observability: cost, agent attribution, call tracking and the summary totals (no database)."""
import asyncio
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.observability import context, pricing, recorder, report


# ---------- pricing ----------
def test_cost_splits_cached_input():
    # gpt-6-luna: 0.10 input, 0.01 cached, 0.50 output per 1M
    assert pricing.cost("gpt-6-luna", 1_000_000, 400_000, 200_000) == pytest.approx(0.06 + 0.004 + 0.10)


def test_cost_unknown_model_or_no_usage():
    assert pricing.cost("no-such-model", 10, 0, 10) is None
    assert pricing.cost("gpt-6-luna", None, None, None) is None


# ---------- attribution ----------
def _call_from(module: str, fn: str = "context.caller_agent()"):
    """Run `fn` as if from code in `module` (its frame's __name__)."""
    return eval(fn, {"__name__": module, "context": context})  # noqa: S307 - fixed test input


@pytest.mark.parametrize("module,agent", [
    ("app.agents.extraction.agent", "extraction"),
    ("app.agents.orchestrator.router", "orchestrator"),
    ("app.specs.compiler", "compiler"),
    ("app.rag.ingest", "ingest"),
    ("app.services.face_match", "face_match"),
])
def test_caller_agent_from_module(module, agent):
    assert _call_from(module) == agent


def test_session_binding_reaches_tasks():
    async def main():
        context.bind_session("s-123")
        inner = await asyncio.create_task(asyncio.sleep(0, result=context.current_session()))
        thread = await asyncio.to_thread(context.current_session)
        return inner, thread

    assert asyncio.run(main()) == ("s-123", "s-123")


def test_turn_is_recorded_with_the_call(monkeypatch):
    out = []
    monkeypatch.setattr(recorder, "save", out.append)

    async def main():
        context.bind_session("s-1")
        context.bind_turn(6)
        async with recorder.track("chat", "gpt-6-luna"):
            pass

    asyncio.run(main())
    assert (out[0]["session_id"], out[0]["turn"]) == ("s-1", 6)


# ---------- tracking ----------
@pytest.fixture
def saved(monkeypatch):
    out = []
    monkeypatch.setattr(recorder, "save", out.append)
    return out


def test_track_ok_records_usage_and_cost(saved):
    async def main():
        async with recorder.track("chat", "gpt-6-luna", "fields") as call:
            call.usage(SimpleNamespace(prompt_tokens=1000, completion_tokens=200,
                                       prompt_tokens_details=SimpleNamespace(cached_tokens=500),
                                       completion_tokens_details=SimpleNamespace(reasoning_tokens=50)))

    asyncio.run(main())
    (doc,) = saved
    assert doc["status"] == "ok" and doc["error"] is None
    assert (doc["input_tokens"], doc["cached_tokens"], doc["output_tokens"], doc["reasoning_tokens"]) == (1000, 500, 200, 50)
    assert doc["cost_usd"] == pytest.approx(pricing.cost("gpt-6-luna", 1000, 500, 200))
    assert doc["latency_ms"] >= 0


def test_embedding_without_usage_has_no_tokens_or_cost(saved):
    async def main():
        async with recorder.track("embedding", "gemini-embedding-2") as call:
            call.usage(None)  # the provider reported no usage: nothing is estimated

    asyncio.run(main())
    assert (saved[0]["input_tokens"], saved[0]["output_tokens"], saved[0]["cost_usd"]) == (None, None, None)
    assert "tokens_estimated" not in saved[0]


def test_first_chunk_latency_is_saved_once(saved):
    async def main():
        async with recorder.track("stream", "gpt-6-luna") as call:
            await asyncio.sleep(0.02)
            call.first_chunk()
            first = call.first_chunk_ms
            await asyncio.sleep(0.02)
            call.first_chunk()  # later chunks do not change it
            assert call.first_chunk_ms == first
        async with recorder.track("chat", "gpt-6-luna"):
            pass

    asyncio.run(main())
    stream, chat = saved
    assert 15 <= stream["first_chunk_ms"] < stream["latency_ms"]
    assert chat["first_chunk_ms"] is None


def test_latency_is_llm_only_and_first_chunk_for_qna():
    qna_stream = {"agent": "qna", "kind": "stream", "status": "ok", "latency_ms": 2000, "first_chunk_ms": 400}
    old_qna_stream = {"agent": "qna", "kind": "stream", "status": "ok", "latency_ms": 1500}  # before first_chunk_ms
    other_stream = {"agent": "eligibility", "kind": "stream", "status": "ok", "latency_ms": 900, "first_chunk_ms": 300}
    chat = {"agent": "qna", "kind": "chat", "status": "ok", "latency_ms": 600}
    embedding = {"agent": "qna", "kind": "embedding", "status": "ok", "latency_ms": 100}
    assert [report.shown_latency(c) for c in (qna_stream, old_qna_stream, other_stream, chat, embedding)] == \
        [400, 1500, 900, 600, None]
    assert report.latency_fields(qna_stream) == {"latency_ms": 400, "first_chunk_ms": 400, "total_latency_ms": 2000}
    assert report.latency_fields(embedding) == {"latency_ms": None, "first_chunk_ms": None, "total_latency_ms": None}
    t = report._totals([qna_stream, chat, embedding])
    assert t["llm_avg_latency_ms"] == 500  # (400 + 600) / 2: first chunk for the Q&A reply, embedding left out


def test_track_error_is_recorded_and_raised(saved):
    async def main():
        async with recorder.track("chat", "gpt-6-luna"):
            raise ValueError("bad json")

    with pytest.raises(ValueError):
        asyncio.run(main())
    assert saved[0]["status"] == "error" and saved[0]["error"] == "ValueError: bad json"


def test_track_cancelled_is_not_an_error(saved):
    async def main():
        async with recorder.track("stream", "gpt-6-luna"):
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(main())
    assert saved[0]["status"] == "cancelled"


def test_prompt_saved_as_text_with_images_replaced(saved):
    msgs = [{"role": "system", "content": "sys"},
            {"role": "user", "content": [{"type": "text", "text": "page 1"},
                                         {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}]},
            {"role": "user", "content": "Extract   the\nfields."}]

    async def main():
        async with recorder.track("chat", "gpt-6-luna", "fields", messages=msgs) as call:
            call.output('{"a": 1}')

    asyncio.run(main())
    doc = saved[0]
    assert doc["prompt"][1]["content"] == "page 1\n[image]"
    assert doc["prompt_preview"] == "Extract the fields."
    assert doc["response"] == '{"a": 1}'
    assert (doc["response_name"], doc["status_code"]) == ("OK", 200)


def test_http_error_name_and_code(saved):
    class BadRequestError(Exception):
        status_code = 400
        body = {"error": {"message": "messages[1].content must be a string"}}

    async def main():
        async with recorder.track("chat", "gpt-6-luna"):
            raise BadRequestError("messages[1].content must be a string")

    with pytest.raises(BadRequestError):
        asyncio.run(main())
    assert (saved[0]["response_name"], saved[0]["status_code"]) == ("BadRequestError", 400)
    assert json.loads(saved[0]["raw_response"]) == {"status_code": 400, "body": BadRequestError.body}


def test_entire_response_is_saved(saved):
    class Fake:  # stands in for an SDK response object
        def __init__(self, data):
            self.data = data

        def model_dump(self, mode="json"):
            return self.data

    async def main():
        async with recorder.track("chat", "gpt-6-luna") as call:
            call.raw(Fake({"id": "r1", "choices": [{"finish_reason": "stop"}]}))
        async with recorder.track("stream", "gpt-6-luna") as call:
            call.raw_chunk(Fake({"id": "c1"}))
            call.raw_chunk(Fake({"id": "c2"}))

    asyncio.run(main())
    assert json.loads(saved[0]["raw_response"]) == {"id": "r1", "choices": [{"finish_reason": "stop"}]}
    assert json.loads(saved[1]["raw_response"])["stream_chunks"] == 2


def test_stream_chunks_are_merged_into_one_response():
    chunks = [
        {"id": "x1", "created": 1, "model": "m", "usage": None, "system_fingerprint": "fp",
         "choices": [{"index": 0, "delta": {"role": "assistant", "content": "", "reasoning": "Think"},
                      "finish_reason": None}]},
        {"id": "x1", "created": 1, "model": "m", "usage": None,
         "choices": [{"index": 0, "delta": {"content": "Home", "reasoning": "ing"}, "finish_reason": None}]},
        {"id": "x1", "created": 1, "model": "m", "usage": None,
         "choices": [{"index": 0, "delta": {"content": " loan"}, "finish_reason": "stop"}]},
        {"id": "x1", "created": 1, "model": "m", "choices": [],
         "usage": {"prompt_tokens": 10, "completion_tokens": 3}},
    ]
    r = recorder.assemble_stream(chunks)
    msg = r["choices"][0]["message"]
    assert (msg["role"], msg["content"], msg["reasoning"]) == ("assistant", "Home loan", "Thinking")
    assert r["choices"][0]["finish_reason"] == "stop"
    assert r["usage"] == {"prompt_tokens": 10, "completion_tokens": 3}
    assert (r["id"], r["system_fingerprint"], r["stream_chunks"]) == ("x1", "fp", 4)


def test_long_text_is_cut():
    assert recorder.cut("x" * 10, 4).startswith("xxxx\n... [cut: 10 characters")
    assert recorder.cut("short", 10) == "short"


@pytest.mark.parametrize("doc,expected", [
    ({"status": "ok"}, ("OK", 200)),
    ({"status": "cancelled"}, ("Cancelled", None)),
    ({"status": "error", "error": "BadRequestError: Error code: 400 - {...}"}, ("BadRequestError", 400)),
    ({"status": "error", "error": "LLMError: refused"}, ("LLMError", None)),
    ({"response_name": "RateLimitError", "status_code": 429}, ("RateLimitError", 429)),
])
def test_outcome_of_new_and_older_records(doc, expected):
    assert report._outcome(doc) == expected


# ---------- summary ----------
def test_totals():
    at = datetime(2026, 12, 3, tzinfo=timezone.utc)
    calls = [
        {"at": at, "status": "ok", "latency_ms": 100, "input_tokens": 10, "output_tokens": 5, "cost_usd": 0.001},
        {"at": at, "status": "ok", "latency_ms": 300, "input_tokens": 20, "output_tokens": 5, "cost_usd": 0.002},
        {"at": at, "status": "error", "latency_ms": 5, "cost_usd": None},
        {"at": at, "status": "cancelled", "latency_ms": 50, "cost_usd": None, "kind": "embedding"},
    ]
    t = report._totals(calls)
    assert (t["calls"], t["errors"], t["cancelled"]) == (4, 1, 1)
    assert (t["llm_calls"], t["embedding_calls"]) == (3, 1)
    assert t["error_rate"] == 0.25
    assert t["llm_avg_latency_ms"] == 200  # successful calls only
    embedding_ok = {"at": at, "status": "ok", "latency_ms": 900, "kind": "embedding"}
    t2 = report._totals([*calls, embedding_ok])
    assert t2["llm_avg_latency_ms"] == 200  # the embedding call is left out
    assert "avg_latency_ms" not in t2  # the average that included embedding calls is gone
    assert (t["input_tokens"], t["output_tokens"]) == (30, 10)
    assert t["cost_usd"] == pytest.approx(0.003) and t["unpriced_calls"] == 2
    assert "p95_latency_ms" not in t
