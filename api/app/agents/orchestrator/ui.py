"""Chat output: events written to the LangGraph custom stream, forwarded by /api/chat as SSE.

Events: message (start a new agent bubble), token (text delta), block (a structured block attached to the
current bubble), why (citations for the bubble's text). Any block may carry `why`, shown only inside a
"Why?" expander.
"""
from __future__ import annotations

from typing import Any

from langgraph.config import get_stream_writer


def _emit(event: str, data: dict[str, Any] | None = None) -> None:
    get_stream_writer()({"event": event, "data": data or {}})


def message() -> None:
    _emit("message")


def token(text: str) -> None:
    if text:
        _emit("token", {"delta": text})


def say(text: str, why: dict[str, Any] | None = None) -> None:
    """A new bubble with this text (template text arrives as one token event)."""
    message()
    token(text)
    if why:
        _emit("why", why)


def block(b: dict[str, Any]) -> None:
    _emit("block", {"block": b})


def status(status_id: str, label: str, state: str) -> None:
    """A one-line status ("busy" with a loader, then "done" or "error"). Sending the same id again
    updates the line already shown instead of adding a new one."""
    block({"type": "status", "id": status_id, "label": label, "state": state})


def error(text: str) -> None:
    message()
    token(text)
    _emit("why", {"error": True})


def why(citations: list[dict[str, Any]] | None = None, rules: list[str] | None = None) -> dict[str, Any] | None:
    seen, cites = set(), []
    for c in citations or []:
        key = (c.get("source"), c.get("section"), c.get("page"))
        if c.get("source") and key not in seen:
            seen.add(key)
            cites.append({"source": c.get("source"), "section": c.get("section"), "page": c.get("page"),
                          "chunk_id": c.get("chunk_id")})
    if not cites and not rules:
        return None
    return {"citations": cites, "rules": list(dict.fromkeys(rules or []))}


def buttons(items: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    return {"type": "buttons", "buttons": [{"label": label, "action": {**action, "label": label}}
                                            for label, action in items]}
