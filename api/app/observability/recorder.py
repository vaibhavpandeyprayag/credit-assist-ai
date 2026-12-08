"""Record every LLM call attempt in the `llm_calls` collection.

    async with recorder.track("chat", model, "fields", messages=msgs) as call:
        r = await client.chat.completions.create(...)
        call.usage(r.usage)
        call.output(r.choices[0].message.content)

One record per attempt (a retried call is two records). status: "ok", "error" (the attempt raised, including
an unusable answer) or "cancelled" (the caller stopped it, e.g. the user left mid-reply). response_name and
status_code name the outcome: "OK" / 200, the exception (e.g. "BadRequestError") and its HTTP status, or
"Cancelled". Latency is measured inside the concurrency semaphore, so it is the model's time, not queueing. A streamed call also saves
first_chunk_ms: the time from the start of the attempt until its first chunk arrived.

The prompt and the response are saved for the Admin call view, as text: an image part is replaced by
"[image]" and long texts are cut (see the *_CHARS limits). raw_response is the whole API response body as
JSON text (for a stream, its chunks merged into one response; for a failed call, the API's error body; for an
embedding, the vectors too). They can hold applicant data from the documents; deleting a conversation clears them
(forget_session).
Saving never slows down or breaks the call: the insert runs in a worker thread and a failure is only logged.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Literal

from app.db import LLM_CALLS, collection
from app.observability import context, pricing

log = logging.getLogger(__name__)

Kind = Literal["chat", "stream", "embedding"]
ERROR_CHARS = 2_000
MESSAGE_CHARS = 40_000  # per prompt message
RESPONSE_CHARS = 50_000
RAW_CHARS = 5_000_000  # the whole API response; keeps a record well under MongoDB's 16 MB document limit
PREVIEW_CHARS = 160

_pending: set[asyncio.Task] = set()
_indexed = False


def cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[:limit]}\n... [cut: {len(text):,} characters in total]"


def _text(content: Any) -> str:
    """A message's content as text: a list of parts is joined, an image part becomes "[image]"."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for p in content:
            if isinstance(p, dict) and p.get("type") == "text":
                out.append(str(p.get("text", "")))
            elif isinstance(p, dict) and p.get("type") == "image_url":
                out.append("[image]")
            else:
                out.append(str(p))
        return "\n".join(out)
    return "" if content is None else str(content)


def prompt_of(messages: list[dict[str, Any]] | None) -> list[dict[str, str]]:
    return [{"role": str(m.get("role", "")), "content": cut(_text(m.get("content")), MESSAGE_CHARS)}
            for m in messages or []]


def preview_of(prompt: list[dict[str, str]]) -> str:
    """The last user message (the instructions), on one line and short."""
    last = next((m["content"] for m in reversed(prompt) if m["role"] in ("user", "input")), "")
    line = re.sub(r"\s+", " ", last).strip()
    return line if len(line) <= PREVIEW_CHARS else line[:PREVIEW_CHARS - 1] + "…"


class Call:
    """One attempt, filled in while it runs."""

    def __init__(self, kind: Kind, model: str, name: str | None, messages: list[dict[str, Any]] | None):
        self.kind, self.model, self.name = kind, model, name
        self.agent = context.caller_agent()
        self.session_id = context.current_session()
        self.turn = context.current_turn()
        self.request_id = context.current_request()  # the API request it was made for, if any
        self.prompt = prompt_of(messages)
        self.input_tokens: int | None = None
        self.cached_tokens: int | None = None
        self.output_tokens: int | None = None
        self.reasoning_tokens: int | None = None
        self._output: list[str] = []
        self._raw: Any = None  # the whole API response body (a list of chunks for a stream)
        self.started = time.perf_counter()  # reset by track() when the attempt starts
        self.first_chunk_ms: float | None = None  # streamed calls: time until the first chunk arrived

    def first_chunk(self) -> None:
        """Note when a stream's first chunk arrives (later calls do nothing)."""
        if self.first_chunk_ms is None:
            self.first_chunk_ms = round((time.perf_counter() - self.started) * 1000, 1)

    def raw(self, response: Any) -> None:
        """Keep the whole API response body (an OpenAI SDK object)."""
        self._raw = _dump(response)

    def raw_chunk(self, chunk: Any) -> None:
        """Keep one chunk of a streamed response; the record saves them all, in order."""
        if not isinstance(self._raw, list):
            self._raw = []
        self._raw.append(_dump(chunk))

    def usage(self, u: Any) -> None:
        """Token counts from an OpenAI-style `usage` object (chat or embeddings); missing parts stay None."""
        if u is None:
            return
        self.input_tokens = getattr(u, "prompt_tokens", None)
        self.output_tokens = getattr(u, "completion_tokens", None)
        if (d := getattr(u, "prompt_tokens_details", None)) is not None:
            self.cached_tokens = getattr(d, "cached_tokens", None)
        if (d := getattr(u, "completion_tokens_details", None)) is not None:
            self.reasoning_tokens = getattr(d, "reasoning_tokens", None)

    def output(self, text: str | None) -> None:
        """Add to the response text (a streamed reply calls this once per delta)."""
        if text:
            self._output.append(text)



@asynccontextmanager
async def track(kind: Kind, model: str, name: str | None = None,
                messages: list[dict[str, Any]] | None = None) -> AsyncIterator[Call]:
    call = Call(kind, model, name, messages)
    started = call.started = time.perf_counter()
    status, error, response_name, status_code = "ok", None, "OK", 200
    try:
        yield call
    except (asyncio.CancelledError, GeneratorExit):
        status, response_name, status_code = "cancelled", "Cancelled", None
        raise
    except Exception as e:
        status, error = "error", f"{type(e).__name__}: {e}"[:ERROR_CHARS]
        response_name, status_code = type(e).__name__, getattr(e, "status_code", None)
        if call._raw is None and getattr(e, "body", None) is not None:  # the API's error response body
            call._raw = {"status_code": status_code, "body": e.body}
        raise
    finally:
        save({
            "at": datetime.now(timezone.utc), "kind": call.kind, "model": call.model, "name": call.name,
            "agent": call.agent, "session_id": call.session_id, "turn": call.turn, "request_id": call.request_id,
            "status": status, "error": error,
            "response_name": response_name, "status_code": status_code,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "first_chunk_ms": call.first_chunk_ms,  # streamed calls only; None otherwise
            "input_tokens": call.input_tokens, "cached_tokens": call.cached_tokens,
            "output_tokens": call.output_tokens, "reasoning_tokens": call.reasoning_tokens,
            "cost_usd": pricing.cost(call.model, call.input_tokens, call.cached_tokens, call.output_tokens),
            "prompt_preview": preview_of(call.prompt), "prompt": call.prompt,
            "response": cut("".join(call._output), RESPONSE_CHARS) if call._output else None,
            "raw_response": _raw_text(call._raw),
        })


def _dump(o: Any) -> Any:
    """An SDK response object as plain JSON data (anything else as text)."""
    try:
        return o.model_dump(mode="json")
    except Exception:  # noqa: BLE001 - not a pydantic object
        return str(o)


TEXT_DELTA_FIELDS = ("content", "reasoning", "reasoning_content", "refusal")  # joined across chunks


def assemble_stream(chunks: list[Any]) -> dict[str, Any]:
    """A streamed response's chunks merged into one response, shaped like a non-streamed chat completion:
    each choice's text fields joined into `message`, the last finish_reason, and the usage and other
    top-level fields from the chunks (the last value that is set). `stream_chunks` says how many there were."""
    out: dict[str, Any] = {}
    choices: dict[int, dict[str, Any]] = {}
    for ch in chunks:
        if not isinstance(ch, dict):
            continue
        for key, value in ch.items():
            if key == "choices":
                continue
            if key in ("id", "created", "model") and key in out:
                continue  # the same in every chunk: keep the first
            if value is not None or key not in out:
                out[key] = value
        for c in ch.get("choices") or []:
            merged = choices.setdefault(c.get("index", 0), {"index": c.get("index", 0), "message": {},
                                                             "finish_reason": None})
            for key, value in (c.get("delta") or {}).items():
                if key in TEXT_DELTA_FIELDS and isinstance(value, str):
                    merged["message"][key] = merged["message"].get(key, "") + value
                elif value is not None or key not in merged["message"]:
                    merged["message"][key] = value
            for key, value in c.items():
                if key not in ("delta", "index") and (value is not None or key not in merged):
                    merged[key] = value
    out["object"] = "chat.completion (assembled from stream)"
    out["choices"] = [choices[i] for i in sorted(choices)]
    out["stream_chunks"] = len(chunks)
    return out


def _raw_text(raw: Any) -> str | None:
    """The whole response as indented JSON text, cut at RAW_CHARS (stored as text so its keys are kept as-is).
    A stream's chunks are saved merged into one response (assemble_stream)."""
    if raw is None:
        return None
    if isinstance(raw, list):
        raw = assemble_stream(raw)
    return cut(json.dumps(raw, ensure_ascii=False, indent=2, default=str), RAW_CHARS)


def save(doc: dict[str, Any]) -> None:
    """Insert in a worker thread (fire and forget); without a running event loop, insert directly."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        _write(doc)
        return
    task = loop.create_task(asyncio.to_thread(_write, doc))
    _pending.add(task)  # keep a reference until it is done
    task.add_done_callback(_pending.discard)


def _write(doc: dict[str, Any]) -> None:
    global _indexed
    try:
        col = collection(LLM_CALLS)
        if not _indexed:
            col.create_index("at")
            col.create_index("session_id")
            col.create_index([("agent", 1), ("at", -1)])  # one agent's calls, newest first
            _indexed = True
        col.insert_one(doc)
    except Exception as e:  # noqa: BLE001 - observability must never break a call
        log.warning("Could not record an LLM call: %s", e)


def forget_session(session_id: str) -> int:
    """Clear the saved prompts and responses of a deleted conversation (the usage figures stay)."""
    r = collection(LLM_CALLS).update_many(
        {"session_id": session_id},
        {"$set": {"prompt": [], "prompt_preview": "[conversation deleted]", "response": None, "raw_response": None}})
    from app.observability import traffic  # its API requests' contents can hold the same data
    traffic.forget_session(session_id)
    return r.modified_count
