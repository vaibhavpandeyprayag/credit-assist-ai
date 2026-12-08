"""API traffic: one record per API request in the `api_requests` collection, and its summary for the Admin.

TrafficMiddleware is a plain ASGI middleware, so a streamed response (POST /api/chat) is timed until its last
byte, not only until its headers. Each record: method, route (the path template, e.g. /api/applications/{number},
so requests to the same endpoint group together), status code, duration, time; and the actual path and query,
the signed-in user and role (from the bearer token), request and response sizes, user agent and a request id.
The request id is a context variable while the request runs, so the model calls and log entries made for it
carry it too (request_detail lists them). Requests to the observability
pages themselves and to /api/health are not recorded. Saving never slows down or breaks a request: the insert
runs in a worker thread and a failure is ignored.
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from bson import ObjectId
from bson.errors import InvalidId

from app.db import API_REQUESTS, APP_LOGS, LLM_CALLS, collection
from app.observability import context
from app.services import users

SKIP_PREFIXES = ("/api/observability", "/api/health")
MAX_REQUESTS = 100_000  # newest requests read for one summary
RECENT_FAILURES = 50

_pending: set[asyncio.Task] = set()
_indexed = False


class TrafficMiddleware:
    def __init__(self, app: Any):
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or not path.startswith("/api/") or path.startswith(SKIP_PREFIXES):
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status = {"code": None}
        sent = {"bytes": 0}
        req_body, resp_body = bytearray(), bytearray()  # kept up to BODY_BYTES
        resp_headers: dict[str, str] = {}
        rid = uuid.uuid4().hex
        token = context.request_id.set(rid)  # model calls and logs made for this request carry its id

        async def receive_wrapper() -> dict:
            message = await receive()
            if message["type"] == "http.request" and len(req_body) < BODY_BYTES:
                req_body.extend((message.get("body") or b"")[:BODY_BYTES - len(req_body)])
            return message

        async def send_wrapper(message: dict) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                resp_headers.update({k.decode("latin-1").lower(): v.decode("latin-1") for k, v in message.get("headers") or []})
            elif message["type"] == "http.response.body":
                chunk = message.get("body") or b""
                sent["bytes"] += len(chunk)
                if len(resp_body) < BODY_BYTES:
                    resp_body.extend(chunk[:BODY_BYTES - len(resp_body)])
            await send(message)

        try:
            await self.app(scope, receive_wrapper, send_wrapper)
        except Exception:
            status["code"] = status["code"] or 500  # unhandled error: the server answers 500
            raise
        finally:
            context.request_id.reset(token)
            route = scope.get("route")  # set by FastAPI when a route matched
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers") or []}
            user = _user_of(headers.get("authorization", ""))
            _save({"at": datetime.now(timezone.utc), "request_id": rid, "method": scope.get("method"),
                   "route": getattr(route, "path", None) or path, "matched": route is not None, "path": path[:500],
                   "query": (scope.get("query_string") or b"").decode("latin-1")[:500] or None,
                   "status": status["code"], "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                   "user": user.get("sub"), "role": user.get("role"),
                   "request_bytes": int(headers["content-length"]) if headers.get("content-length", "").isdigit() else None,
                   "response_bytes": sent["bytes"], "user_agent": headers.get("user-agent", "")[:300] or None,
                   "session_id": _session_of(scope, bytes(req_body), headers.get("content-type", "")),
                   "request": {"headers": _masked_headers(headers),
                               "body": _body_text(bytes(req_body), headers.get("content-type", ""),
                                                  int(headers.get("content-length") or 0) if headers.get("content-length", "").isdigit() else len(req_body))},
                   "response": {"headers": _masked_headers(resp_headers),
                                "body": _body_text(bytes(resp_body), resp_headers.get("content-type", ""), sent["bytes"])}})


# ---------- request and response contents ----------
BODY_BYTES = 4 * 1024 * 1024  # 4 MB kept per body; longer bodies are cut (two bodies stay under MongoDB's 16 MB)
SECRET_HEADERS = {"authorization", "cookie", "set-cookie"}
SECRET_KEYS = ("password", "token", "secret")  # JSON keys containing these are masked
TEXT_TYPES = ("application/json", "text/", "application/x-www-form-urlencoded")


def _masked_headers(headers: dict[str, str]) -> dict[str, str]:
    return {k: ("***" if k in SECRET_HEADERS else v[:1000]) for k, v in headers.items()}


def _mask(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: "***" if any(s in str(k).lower() for s in SECRET_KEYS) else _mask(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_mask(v) for v in value]
    return value


def _body_text(data: bytes, content_type: str, total: int) -> str | None:
    """A body as text for the details page: JSON with secrets masked, other text as it is, and only a
    description for files and binary content (an upload, a PDF report)."""
    if not data and not total:
        return None
    ct = content_type.split(";")[0].strip().lower()
    if not any(ct.startswith(t) for t in TEXT_TYPES):
        return f"[{ct or 'unknown type'} content, {total:,} bytes: not shown]"
    text = data.decode("utf-8", errors="replace")
    if ct == "application/json" and len(data) < BODY_BYTES:
        try:
            text = json.dumps(_mask(json.loads(text)), ensure_ascii=False, indent=2)
        except ValueError:
            pass
    if total > len(data):
        text += f"\n... [cut: {total:,} bytes in total]"
    return text


def _session_of(scope: dict, body: bytes, content_type: str) -> str | None:
    """The chat session a request is about (from the path or a JSON body), so deleting the conversation can
    clear this record's contents."""
    sid = (scope.get("path_params") or {}).get("session_id")
    if sid:
        return str(sid)
    if content_type.startswith("application/json") and body:
        try:
            data = json.loads(body)
            return data.get("session_id") if isinstance(data, dict) and isinstance(data.get("session_id"), str) else None
        except ValueError:
            return None
    return None


def forget_session(session_id: str) -> int:
    """Clear the request and response contents of a deleted conversation's API requests (the rest stays)."""
    return collection(API_REQUESTS).update_many(
        {"session_id": session_id}, {"$set": {"request.body": "[conversation deleted]", "response.body": None}}).modified_count


def _user_of(authorization: str) -> dict[str, Any]:
    """The username and role in a bearer token (signature checked, expiry not: an expired sign-in still names
    who made the request); {} without a valid token."""
    if not authorization.lower().startswith("bearer "):
        return {}
    try:
        return jwt.decode(authorization[7:].strip(), users._secret, algorithms=[users.ALGORITHM],
                          issuer=users.ISSUER, options={"verify_exp": False})
    except jwt.InvalidTokenError:
        return {}


def _save(doc: dict[str, Any]) -> None:
    try:
        task = asyncio.get_running_loop().create_task(asyncio.to_thread(_write, doc))
    except RuntimeError:
        return
    _pending.add(task)
    task.add_done_callback(_pending.discard)


def _write(doc: dict[str, Any]) -> None:
    global _indexed
    try:
        col = collection(API_REQUESTS)
        if not _indexed:
            col.create_index("at")
            collection(LLM_CALLS).create_index("request_id")
            collection(APP_LOGS).create_index("request_id")
            _indexed = True
        col.insert_one(doc)
    except Exception:  # noqa: BLE001 - traffic recording must never break a request
        pass


def request_detail(req_id: str) -> dict[str, Any] | None:
    """One API request: its record, and the model calls and log entries made while handling it (requests
    recorded before request ids were saved have neither)."""
    from app.observability.report import _outcome, latency_fields  # the same call fields as the call lists
    from app.observability.sessions import CALL_FIELDS

    try:
        d = collection(API_REQUESTS).find_one({"_id": ObjectId(req_id)})
    except InvalidId:
        return None
    if not d:
        return None
    rid = d.get("request_id")
    calls, logs = [], []
    if rid:
        for c in collection(LLM_CALLS).find({"request_id": rid}, CALL_FIELDS).sort("at", 1):
            name, code = _outcome(c)
            calls.append({**{k: v for k, v in c.items() if k != "_id"}, **latency_fields(c), "id": str(c["_id"]),
                          "response_name": name, "status_code": code})
        logs = [{**{k: v for k, v in x.items() if k != "_id"}, "id": str(x["_id"])}
                for x in collection(APP_LOGS).find({"request_id": rid}).sort("at", 1).limit(200)]
    return {**{k: v for k, v in d.items() if k != "_id"}, "id": req_id, "kind": _kind(d.get("status")),
            "calls": calls, "logs": logs}


def _kind(status: int | None) -> str:
    if status is None:
        return "no_response"  # the client left before the response started
    return "server_error" if status >= 500 else "client_error" if status >= 400 else "ok"


def _totals(reqs: list[dict[str, Any]]) -> dict[str, Any]:
    durations = [r["duration_ms"] for r in reqs if r.get("duration_ms") is not None]
    kinds = [_kind(r.get("status")) for r in reqs]
    return {
        "requests": len(reqs), "client_errors": kinds.count("client_error"), "server_errors": kinds.count("server_error"),
        "no_response": kinds.count("no_response"),
        "avg_ms": sum(durations) / len(durations) if durations else None,
        "max_ms": max(durations, default=None),
        "last_at": max((r["at"] for r in reqs if r.get("at")), default=None),
    }


MAX_LISTED = 500


def requests_list(days: int, limit: int = MAX_LISTED, method: str | None = None,
                  route: str | None = None) -> dict[str, Any]:
    """The newest API requests in the last `days` days (0: all time), each with its endpoint, status and time;
    only one endpoint's when `method` and `route` are given."""
    since = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    query: dict[str, Any] = {"at": {"$gte": since}} if since else {}
    if method and route:
        query.update({"method": method, "route": route})
    col = collection(API_REQUESTS)
    docs = col.find(query, {"at": 1, "method": 1, "route": 1, "status": 1, "duration_ms": 1}) \
        .sort("at", -1).limit(min(limit, MAX_LISTED))
    rows = [{"id": str(d["_id"]), **{k: d.get(k) for k in ("at", "method", "route", "status", "duration_ms")}}
            for d in docs]  # id: the record's id, for its details page
    return {"days": days, "method": method, "route": route, "total": col.count_documents(query), "requests": rows}


def api_routes(app: Any) -> list[tuple[str, str]]:
    """Every (method, route) of the app that is recorded: /api routes, without the skipped ones."""
    out = set()
    for r in getattr(app, "routes", []):
        path, methods = getattr(r, "path", ""), getattr(r, "methods", None) or set()
        if path.startswith("/api/") and not path.startswith(SKIP_PREFIXES):
            out.update((m, path) for m in methods if m != "HEAD")
    return sorted(out, key=lambda mp: (mp[1], mp[0]))


def summary(days: int, routes: list[tuple[str, str]] | None = None) -> dict[str, Any]:
    """Requests in the last `days` days (0: all time): totals, by endpoint, and the latest failed requests.
    `routes` (from api_routes) lists every endpoint, so one without requests is shown with zeros."""
    since = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    query = {"at": {"$gte": since}} if since else {}
    reqs = list(collection(API_REQUESTS).find(query, {"_id": 0, "at": 1, "method": 1, "route": 1, "status": 1,
                                                       "duration_ms": 1}).sort("at", -1).limit(MAX_REQUESTS))
    by_endpoint: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in reqs:
        by_endpoint[(r.get("method") or "-", r.get("route") or "-")].append(r)
    for key in routes or []:
        by_endpoint.setdefault(key, [])  # an endpoint with no requests yet
    endpoints = sorted(({"method": m, "route": p, **_totals(rs)} for (m, p), rs in by_endpoint.items()),
                       key=lambda e: (-e["requests"], e["route"], e["method"]))
    failures = [{k: r.get(k) for k in ("at", "method", "route", "status", "duration_ms")}
                for r in reqs if _kind(r.get("status")) != "ok"][:RECENT_FAILURES]
    return {"days": days, "since": since, "truncated": len(reqs) == MAX_REQUESTS, "totals": _totals(reqs),
            "endpoints": endpoints, "recent_failures": failures}
