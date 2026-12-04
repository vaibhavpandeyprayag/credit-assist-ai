"""Sessions for the Admin: each conversation with its LLM usage, and one conversation turn by turn.

A call made while answering a chat turn carries `turn`: the index in the saved transcript where that turn's
messages start (see context.bind_turn). The session view uses it to show each turn's usage under its
messages. Calls recorded before turns were tracked have no `turn` and are listed separately.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.db import APPLICATIONS, LLM_CALLS, SESSIONS, USERS, collection
from app.observability.report import _outcome, latency_fields

MAX_SESSIONS = 200
TITLE_CHARS = 80
CALL_FIELDS = {"at": 1, "agent": 1, "kind": 1, "model": 1, "name": 1, "prompt_preview": 1, "status": 1, "error": 1, "response_name": 1,
               "status_code": 1, "latency_ms": 1, "first_chunk_ms": 1, "input_tokens": 1, "cached_tokens": 1, "output_tokens": 1,
               "cost_usd": 1, "turn": 1}


def _title(messages: list[dict[str, Any]], product: str | None) -> str:
    first = next((m.get("text") or "" for m in messages if m.get("role") == "user"), "").strip()
    return (f"{product} application" if product else first or "Conversation")[:TITLE_CHARS]


def _applications(session_ids: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for a in collection(APPLICATIONS).find({"session_id": {"$in": session_ids}}, {"session_id": 1}) \
            .sort("submitted_at", 1):
        out[a["session_id"]].append(a["_id"])
    return out


def _usage(session_ids: list[str]) -> dict[str, dict[str, Any]]:
    rows = collection(LLM_CALLS).aggregate([
        {"$match": {"session_id": {"$in": session_ids}}},
        {"$group": {"_id": "$session_id", "calls": {"$sum": 1},
                    "embedding_calls": {"$sum": {"$cond": [{"$eq": ["$kind", "embedding"]}, 1, 0]}},
                    "errors": {"$sum": {"$cond": [{"$eq": ["$status", "error"]}, 1, 0]}},
                    "input_tokens": {"$sum": {"$ifNull": ["$input_tokens", 0]}},
                    "output_tokens": {"$sum": {"$ifNull": ["$output_tokens", 0]}},
                    "cost_usd": {"$sum": {"$ifNull": ["$cost_usd", 0]}}}},
    ])
    return {r["_id"]: {**{k: v for k, v in r.items() if k != "_id"}, "llm_calls": r["calls"] - r["embedding_calls"]}
            for r in rows}


EMPTY_USAGE = {"calls": 0, "llm_calls": 0, "embedding_calls": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0,
               "cost_usd": 0.0}


def list_sessions(limit: int = MAX_SESSIONS) -> dict[str, Any]:
    """Every conversation with at least one message, most recently active first, with its LLM usage."""
    query = {"messages.0": {"$exists": True}}
    docs = list(collection(SESSIONS).aggregate([
        {"$match": query},
        {"$sort": {"updated_at": -1}},
        {"$limit": limit},
        {"$project": {"owner": 1, "created_at": 1, "updated_at": 1, "message_count": {"$size": "$messages"},
                      "product": "$state.product.name",
                      "first_messages": {"$slice": ["$messages", 4]}}},
    ]))
    ids = [d["_id"] for d in docs]
    usage, apps = _usage(ids), _applications(ids)
    owners = {d.get("owner") for d in docs if d.get("owner")}
    roles = {u["_id"]: u.get("role") for u in collection(USERS).find({"_id": {"$in": list(owners)}}, {"role": 1})}
    sessions = [{
        "session_id": d["_id"], "title": _title(d.get("first_messages") or [], d.get("product")),
        "owner": d.get("owner"), "owner_role": roles.get(d.get("owner")),
        "product": d.get("product"), "application_numbers": apps.get(d["_id"], []),
        "message_count": d.get("message_count", 0), "created_at": d.get("created_at"),
        "updated_at": d.get("updated_at"), **usage.get(d["_id"], EMPTY_USAGE),
    } for d in docs]
    return {"sessions": sessions, "total": collection(SESSIONS).count_documents(query)}


def session_detail(session_id: str) -> dict[str, Any] | None:
    """The conversation's messages and its LLM calls (each with the turn it belongs to), oldest first."""
    doc = collection(SESSIONS).find_one({"_id": session_id}, {"owner": 1, "messages": 1, "created_at": 1,
                                                              "updated_at": 1, "state.product.name": 1})
    if not doc:
        return None
    calls = []
    for c in collection(LLM_CALLS).find({"session_id": session_id}, CALL_FIELDS).sort("at", 1):
        name, code = _outcome(c)
        calls.append({**{k: v for k, v in c.items() if k != "_id"}, **latency_fields(c), "id": str(c["_id"]),
                      "response_name": name, "status_code": code})
    product = ((doc.get("state") or {}).get("product") or {}).get("name")
    messages = doc.get("messages", [])
    return {
        "session_id": session_id, "title": _title(messages, product), "owner": doc.get("owner"),
        "product": product, "application_numbers": _applications([session_id]).get(session_id, []),
        "created_at": doc.get("created_at"), "updated_at": doc.get("updated_at"),
        "messages": messages, "calls": calls, "usage": _usage([session_id]).get(session_id) or EMPTY_USAGE,
    }
