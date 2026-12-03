"""Observability: cost, agent attribution, call tracking and the summary totals (no database)."""
import asyncio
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


def test_embedding_without_usage_is_estimated(saved):
    async def main():
        async with recorder.track("embedding", "gemini-embedding-2") as call:
            call.usage(None)
            call.estimate_input(["a" * 40, "b" * 10])

    asyncio.run(main())
    assert saved[0]["input_tokens"] == 13 and saved[0]["tokens_estimated"] is True
    assert saved[0]["cost_usd"] == pytest.approx(13 * 0.20 / 1_000_000)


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

    async def main():
        async with recorder.track("chat", "gpt-6-luna"):
            raise BadRequestError("messages[1].content must be a string")

    with pytest.raises(BadRequestError):
        asyncio.run(main())
    assert (saved[0]["response_name"], saved[0]["status_code"]) == ("BadRequestError", 400)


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
def test_totals_and_p95():
    at = datetime(2026, 12, 3, tzinfo=timezone.utc)
    calls = [
        {"at": at, "status": "ok", "latency_ms": 100, "input_tokens": 10, "output_tokens": 5, "cost_usd": 0.001},
        {"at": at, "status": "ok", "latency_ms": 300, "input_tokens": 20, "output_tokens": 5, "cost_usd": 0.002},
        {"at": at, "status": "error", "latency_ms": 5, "cost_usd": None},
        {"at": at, "status": "cancelled", "latency_ms": 50, "cost_usd": None},
    ]
    t = report._totals(calls)
    assert (t["calls"], t["errors"], t["cancelled"]) == (4, 1, 1)
    assert t["error_rate"] == 0.25
    assert t["avg_latency_ms"] == 200  # successful calls only
    assert (t["input_tokens"], t["output_tokens"]) == (30, 10)
    assert t["cost_usd"] == pytest.approx(0.003) and t["unpriced_calls"] == 2
    assert report.p95([float(i) for i in range(1, 101)]) == 95
    assert report.p95([]) is None
