"""Record every LLM call attempt in the `llm_calls` collection.

    async with recorder.track("chat", model, "fields", messages=msgs) as call:
        r = await client.chat.completions.create(...)
        call.usage(r.usage)
        call.output(r.choices[0].message.content)

One record per attempt (a retried call is two records). status: "ok", "error" (the attempt raised, including
an unusable answer) or "cancelled" (the caller stopped it, e.g. the user left mid-reply). response_name and
status_code name the outcome: "OK" / 200, the exception (e.g. "BadRequestError") and its HTTP status, or
"Cancelled". Latency is measured inside the concurrency semaphore, so it is the model's time, not queueing.

The prompt and the response are saved for the Admin call view, as text: an image part is replaced by
"[image]" and long texts are cut (see the *_CHARS limits). They can hold applicant data from the documents;
deleting a conversation clears them (forget_session).
Saving never slows down or breaks the call: the insert runs in a worker thread and a failure is only logged.
"""
from __future__ import annotations

import asyncio
import logging
import math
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
PREVIEW_CHARS = 160
CHARS_PER_TOKEN = 4  # rough average for English text, used only when the provider reports no usage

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
        self.prompt = prompt_of(messages)
        self.input_tokens: int | None = None
        self.cached_tokens: int | None = None
        self.output_tokens: int | None = None
        self.reasoning_tokens: int | None = None
        self.estimated = False
        self._output: list[str] = []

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

    def estimate_input(self, texts: list[str]) -> None:
        """When the provider reports no usage (some embedding endpoints), estimate the input tokens
        from the text length, and mark the record as estimated."""
        if self.input_tokens is None:
            self.input_tokens = sum(math.ceil(len(t) / CHARS_PER_TOKEN) for t in texts)
            self.estimated = True


@asynccontextmanager
async def track(kind: Kind, model: str, name: str | None = None,
                messages: list[dict[str, Any]] | None = None) -> AsyncIterator[Call]:
    call = Call(kind, model, name, messages)
    started = time.perf_counter()
    status, error, response_name, status_code = "ok", None, "OK", 200
    try:
        yield call
    except (asyncio.CancelledError, GeneratorExit):
        status, response_name, status_code = "cancelled", "Cancelled", None
        raise
    except Exception as e:
        status, error = "error", f"{type(e).__name__}: {e}"[:ERROR_CHARS]
        response_name, status_code = type(e).__name__, getattr(e, "status_code", None)
        raise
    finally:
        save({
            "at": datetime.now(timezone.utc), "kind": call.kind, "model": call.model, "name": call.name,
            "agent": call.agent, "session_id": call.session_id, "status": status, "error": error,
            "response_name": response_name, "status_code": status_code,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "input_tokens": call.input_tokens, "cached_tokens": call.cached_tokens,
            "output_tokens": call.output_tokens, "reasoning_tokens": call.reasoning_tokens,
            "tokens_estimated": call.estimated,
            "cost_usd": pricing.cost(call.model, call.input_tokens, call.cached_tokens, call.output_tokens),
            "prompt_preview": preview_of(call.prompt), "prompt": call.prompt,
            "response": cut("".join(call._output), RESPONSE_CHARS) if call._output else None,
        })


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
        {"$set": {"prompt": [], "prompt_preview": "[conversation deleted]", "response": None}})
    return r.modified_count
