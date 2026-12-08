"""Which agent and which conversation an LLM call belongs to.

The conversation and the turn are context variables set once per chat turn (bind_session, bind_turn);
asyncio tasks and asyncio.to_thread copy them, so every call made while answering that turn carries them.
The agent is read from the call stack: the innermost caller inside app/agents/<agent>/ names it, so no
agent has to pass anything. Spec compilation (app/specs) is reported as "compiler", policy indexing as "ingest".
"""
from __future__ import annotations

import sys
from contextvars import ContextVar

_session: ContextVar[str | None] = ContextVar("observability_session", default=None)
_turn: ContextVar[int | None] = ContextVar("observability_turn", default=None)
# The API request being handled (set by traffic.TrafficMiddleware); model calls and logs made while handling
# it carry its id, so the request's details page can list them.
request_id: ContextVar[str | None] = ContextVar("observability_request", default=None)


def current_request() -> str | None:
    return request_id.get()

AGENTS_PREFIX = "app.agents."
SKIP = ("app.llm", "app.observability", "app.rag.retriever", "app.rag.store", "contextlib", "asyncio")


def bind_session(session_id: str | None) -> None:
    """Attribute the LLM calls made from here on (in this task and the tasks it starts) to a conversation."""
    _session.set(session_id)


def current_session() -> str | None:
    return _session.get()


def bind_turn(first_message: int | None) -> None:
    """Attribute the LLM calls made from here on to the chat turn whose messages start at this index of the
    conversation's saved transcript (so the session view can show each turn's usage under its messages)."""
    _turn.set(first_message)


def current_turn() -> int | None:
    return _turn.get()


def caller_agent() -> str:
    """The agent (or other component) that made the LLM call being recorded."""
    frame = sys._getframe(1)
    while frame is not None:
        module = frame.f_globals.get("__name__", "")
        if module.startswith(AGENTS_PREFIX):
            return module[len(AGENTS_PREFIX):].split(".")[0]
        if module.startswith("app.specs"):
            return "compiler"
        if module.startswith("app.rag.ingest"):
            return "ingest"
        if module.startswith("app.") and not module.startswith(SKIP):
            return module.rsplit(".", 1)[-1]
        frame = frame.f_back
    return "other"
