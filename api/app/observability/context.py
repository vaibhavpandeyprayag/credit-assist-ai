"""Which agent and which conversation an LLM call belongs to.

The conversation is a context variable set once per chat turn (bind_session); asyncio tasks and
asyncio.to_thread copy it, so every call made while answering that turn carries it.
The agent is read from the call stack: the innermost caller inside app/agents/<agent>/ names it, so no
agent has to pass anything. Spec compilation (app/specs) is reported as "compiler", policy indexing as "ingest".
"""
from __future__ import annotations

import sys
from contextvars import ContextVar

_session: ContextVar[str | None] = ContextVar("observability_session", default=None)

AGENTS_PREFIX = "app.agents."
SKIP = ("app.llm", "app.observability", "app.rag.retriever", "app.rag.store", "contextlib", "asyncio")


def bind_session(session_id: str | None) -> None:
    """Attribute the LLM calls made from here on (in this task and the tasks it starts) to a conversation."""
    _session.set(session_id)


def current_session() -> str | None:
    return _session.get()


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
