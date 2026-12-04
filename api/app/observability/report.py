"""The Admin dashboard summary, computed from `llm_calls`.

    usage by agent: calls, errors, cancelled, average LLM latency (successful LLM calls only; a Q&A streamed
    reply counts its time to first chunk; embedding calls have no latency; see shown_latency)
    tokens and cost: by agent, and by application (the conversation it was made in)

A conversation is joined with its saved state (owner, product, current application number) and with every
application submitted from it. Calls made outside a conversation (policy indexing, scripts) are reported
separately as `unattributed`. Spec compilation is shared (its result is cached), but it is counted for the
conversation that triggered it, since that is where the cost was paid.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId

from app.db import APPLICATIONS, LLM_CALLS, SESSIONS, collection
from app.observability import pricing, recorder

MAX_CALLS = 200_000  # newest calls read for one summary
MAX_APPLICATIONS = 100
RECENT_ERRORS = 5
FIELDS = {"_id": 0, "at": 1, "kind": 1, "model": 1, "agent": 1, "session_id": 1, "status": 1, "error": 1,
          "latency_ms": 1, "first_chunk_ms": 1, "input_tokens": 1, "cached_tokens": 1, "output_tokens": 1, "reasoning_tokens": 1,
          "cost_usd": 1}


FIRST_CHUNK_AGENTS = {"qna"}  # their streamed replies are timed to the first chunk (when the answer starts)


def uses_first_chunk(c: dict[str, Any]) -> bool:
    return c.get("agent") in FIRST_CHUNK_AGENTS and c.get("kind") == "stream" and c.get("first_chunk_ms") is not None


def shown_latency(c: dict[str, Any]) -> float | None:
    """The latency shown and averaged for a call. Only LLM latency is used:
    - an embedding call has none (None: left out of every average and shown as no data);
    - a Q&A streamed reply: the time to its first chunk (first_chunk_ms);
    - any other LLM call: the whole call (latency_ms)."""
    if c.get("kind") == "embedding":
        return None
    if uses_first_chunk(c):
        return c["first_chunk_ms"]
    return c.get("latency_ms")


def latency_fields(c: dict[str, Any]) -> dict[str, Any]:
    """A call's latency fields for the pages: latency_ms is the shown latency (shown_latency); for a Q&A
    streamed reply, first_chunk_ms and total_latency_ms (the whole reply) too, otherwise None."""
    first = uses_first_chunk(c)
    return {"latency_ms": shown_latency(c), "first_chunk_ms": c["first_chunk_ms"] if first else None,
            "total_latency_ms": c.get("latency_ms") if first else None}


def _totals(calls: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [c for c in calls if c.get("status") == "ok"]
    errors = sum(1 for c in calls if c.get("status") == "error")
    llm_latencies = [v for v in (shown_latency(c) for c in ok) if v is not None]  # embedding calls give None
    costs = [c["cost_usd"] for c in calls if c.get("cost_usd") is not None]

    def tokens(key: str) -> int:
        return sum(c.get(key) or 0 for c in calls)

    embedding_calls = sum(1 for c in calls if c.get("kind") == "embedding")
    return {
        "calls": len(calls), "llm_calls": len(calls) - embedding_calls, "embedding_calls": embedding_calls,
        "errors": errors, "cancelled": sum(1 for c in calls if c.get("status") == "cancelled"),
        "error_rate": errors / len(calls) if calls else 0.0,
        # Average latency of successful LLM calls (see shown_latency); embedding calls are not counted.
        "llm_avg_latency_ms": sum(llm_latencies) / len(llm_latencies) if llm_latencies else None,
        "input_tokens": tokens("input_tokens"), "cached_tokens": tokens("cached_tokens"),
        "output_tokens": tokens("output_tokens"), "reasoning_tokens": tokens("reasoning_tokens"),
        "cost_usd": sum(costs), "unpriced_calls": sum(1 for c in calls if c.get("cost_usd") is None),
        "last_at": max((c["at"] for c in calls if c.get("at")), default=None),
    }


def _applications(by_session: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    ids = sorted(by_session, key=lambda s: max(c["at"] for c in by_session[s]), reverse=True)[:MAX_APPLICATIONS]
    sessions = {d["_id"]: d for d in collection(SESSIONS).find(
        {"_id": {"$in": ids}}, {"owner": 1, "state.product.name": 1, "state.application_number": 1})}
    submitted: dict[str, list[str]] = defaultdict(list)
    for a in collection(APPLICATIONS).find({"session_id": {"$in": ids}}, {"session_id": 1}).sort("submitted_at", 1):
        submitted[a["session_id"]].append(a["_id"])
    rows = []
    for sid in ids:
        s = sessions.get(sid)
        state = (s or {}).get("state") or {}
        rows.append({
            "session_id": sid, "deleted": s is None, "owner": (s or {}).get("owner"),
            "product": (state.get("product") or {}).get("name"), "application_numbers": submitted.get(sid, []),
            **_totals(by_session[sid]),
        })
    return rows


MAX_LIST = 500


_CODE = re.compile(r"Error code: (\d{3})")


def _outcome(d: dict[str, Any]) -> tuple[str, int | None]:
    """(response name, HTTP status code). Calls recorded before these fields existed are read from the
    status and the error text ("BadRequestError: Error code: 400 - ...")."""
    if d.get("response_name"):
        return d["response_name"], d.get("status_code")
    if d.get("status") == "ok":
        return "OK", 200
    if d.get("status") == "cancelled":
        return "Cancelled", None
    err = d.get("error") or ""
    code = _CODE.search(err)
    return (err.split(":", 1)[0] or "Error"), (int(code.group(1)) if code else None)


def calls_of(agent: str, days: int, limit: int = 200) -> dict[str, Any]:
    """One agent's calls, newest first: when, a short prompt, the response name and code, latency."""
    query: dict[str, Any] = {"agent": agent}
    if days:
        query["at"] = {"$gte": datetime.now(timezone.utc) - timedelta(days=days)}
    col = collection(LLM_CALLS)
    docs = col.find(query, {"at": 1, "agent": 1, "kind": 1, "model": 1, "status": 1, "latency_ms": 1, "first_chunk_ms": 1,
                            "error": 1, "response_name": 1,
                            "status_code": 1, "prompt_preview": 1, "input_tokens": 1, "cached_tokens": 1,
                            "output_tokens": 1, "cost_usd": 1}).sort("at", -1).limit(min(limit, MAX_LIST))
    calls = []
    for d in docs:
        name, code = _outcome(d)
        calls.append({"id": str(d["_id"]), "at": d.get("at"), "kind": d.get("kind"), "model": d.get("model"),
                      "status": d.get("status"),
                      "prompt_preview": d.get("prompt_preview"), "response_name": name, "status_code": code,
                      **latency_fields(d), "input_tokens": d.get("input_tokens"),
                      "cached_tokens": d.get("cached_tokens"), "output_tokens": d.get("output_tokens"),
                      "cost_usd": d.get("cost_usd")})
    return {"agent": agent, "days": days, "total": col.count_documents(query), "calls": calls}


def call_detail(call_id: str) -> dict[str, Any] | None:
    """Everything saved for one call, with the application(s) submitted from its conversation."""
    try:
        oid = ObjectId(call_id)
    except InvalidId:
        return None
    d = collection(LLM_CALLS).find_one({"_id": oid})
    if not d:
        return None
    name, code = _outcome(d)
    sid = d.get("session_id")
    numbers = [a["_id"] for a in collection(APPLICATIONS).find({"session_id": sid}, {"_id": 1})] if sid else []
    out = {**{k: v for k, v in d.items() if k != "_id"}, **latency_fields(d), "id": call_id, "response_name": name,
           "status_code": code, "application_numbers": numbers, "prompt": d.get("prompt"),
           "response": d.get("response")}
    raw = d.get("raw_response")
    if isinstance(raw, str) and raw.startswith("["):  # a stream saved as its chunk list: show it merged
        try:
            out["raw_response"] = recorder._raw_text(json.loads(raw))
        except ValueError:
            pass  # cut at RAW_CHARS: leave it as saved
    return out


def models(days: int) -> dict[str, Any]:
    """Each model used in the period: its type (LLM or embedding), usage, cost, price and the agents using it."""
    since = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    query = {"at": {"$gte": since}} if since else {}
    calls = list(collection(LLM_CALLS).find(query, FIELDS).sort("at", -1).limit(MAX_CALLS))
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in calls:
        by_model[c.get("model") or "unknown"].append(c)
    rows = [{
        "model": m, "type": "embedding" if any(c.get("kind") == "embedding" for c in cs) else "llm",
        "agents": sorted({c.get("agent") or "other" for c in cs}), "price": pricing.price_of(m), **_totals(cs),
    } for m, cs in by_model.items()]
    rows.sort(key=lambda r: (r["type"] != "llm", -r["calls"]))
    return {"days": days, "since": since, "truncated": len(calls) == MAX_CALLS, "models": rows}


def summary(days: int) -> dict[str, Any]:
    """The dashboard for the last `days` days (0: all time)."""
    since = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    query = {"at": {"$gte": since}} if since else {}
    calls = list(collection(LLM_CALLS).find(query, FIELDS).sort("at", -1).limit(MAX_CALLS))

    by_agent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_session: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in calls:
        by_agent[c.get("agent") or "other"].append(c)
        if c.get("session_id"):
            by_session[c["session_id"]].append(c)

    agents = sorted(({"agent": a, **_totals(cs)} for a, cs in by_agent.items()), key=lambda r: -r["calls"])
    errors = [{"at": c["at"], "agent": c.get("agent"), "model": c.get("model"), "error": c.get("error"),
               "session_id": c.get("session_id")} for c in calls if c.get("status") == "error"][:RECENT_ERRORS]
    submitted = {"submitted_at": {"$gte": since}} if since else {}
    return {
        "days": days, "since": since, "truncated": len(calls) == MAX_CALLS,
        # sessions: conversations that made an LLM call in the period; applications: submitted in the period
        "counts": {"sessions": len(by_session),
                   "applications": collection(APPLICATIONS).count_documents(submitted)},
        "totals": _totals(calls), "by_agent": agents, "by_application": _applications(by_session),
        "unattributed": _totals([c for c in calls if not c.get("session_id")]),
        "recent_errors": errors, "prices": pricing.PRICES,
    }
