"""Uploads for the Admin: statistics of the files uploaded across sessions, and the list of files.

Read from the `files` collection (one record per uploaded file: size, type, pages read and whether each page
had a text layer or was an image), joined with each file's session: its owner, and what the document
classification assigned the file's pages to (state.assignments, named by state.required_documents).
A deleted conversation deletes its files, so they are no longer counted.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import FILES, LLM_CALLS, SESSIONS, USERS, collection

MAX_FILES = 2_000  # newest files read for one summary
MAX_LISTED = 200
FILE_FIELDS = {"session_id": 1, "name": 1, "size": 1, "kind": 1, "content_type": 1, "sha256": 1,
               "page_count": 1, "pages_read": 1, "page_sources": 1, "created_at": 1}


def _sessions(ids: list[str]) -> dict[str, dict[str, Any]]:
    docs = collection(SESSIONS).find({"_id": {"$in": ids}}, {"owner": 1, "state.assignments": 1,
                                                            "state.required_documents": 1})
    return {d["_id"]: d for d in docs}


def _documents_of(session: dict[str, Any] | None) -> dict[str, list[dict[str, Any]]]:
    """file_id -> the parts of the file the classification assigned, each {document, pages, by}."""
    state = (session or {}).get("state") or {}
    names = {d.get("doc_id"): d.get("name") for d in state.get("required_documents") or []}
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for a in state.get("assignments") or []:
        out[a.get("file_id")].append({"document": names.get(a.get("doc_id"), a.get("doc_id")) if a.get("doc_id") else None,
                                      "pages": a.get("pages") or [], "by": a.get("by")})
    return out


def summary(days: int) -> dict[str, Any]:
    """Upload statistics for the last `days` days (0: all time), and the newest files."""
    since = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    query = {"created_at": {"$gte": since}} if since else {}
    files = list(collection(FILES).find(query, FILE_FIELDS).sort("created_at", -1).limit(MAX_FILES))
    sessions = _sessions(sorted({f["session_id"] for f in files if f.get("session_id")}))
    owners = {s.get("owner") for s in sessions.values() if s.get("owner")}
    roles = {u["_id"]: u.get("role") for u in collection(USERS).find({"_id": {"$in": list(owners)}}, {"role": 1})}
    docs_by_session = {sid: _documents_of(s) for sid, s in sessions.items()}

    by_type: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "bytes": 0, "pages": 0})
    by_document: Counter[str] = Counter()
    text_pages = image_pages = 0
    listed = []
    hashes = Counter(f.get("sha256") for f in files if f.get("sha256"))
    for f in files:
        kind = "PDF" if f.get("kind") == "pdf" else "Image" if f.get("kind") == "image" else (f.get("kind") or "Other")
        sources = f.get("page_sources") or []
        texts = sum(1 for s in sources if s == "text")
        text_pages += texts
        image_pages += len(sources) - texts
        t = by_type[kind]
        t["files"] += 1
        t["bytes"] += f.get("size") or 0
        t["pages"] += f.get("pages_read") or 0
        parts = docs_by_session.get(f.get("session_id"), {}).get(f["_id"], [])
        for p in parts:
            by_document[p["document"] or "Not classified"] += 1
        if not parts:
            by_document["Not classified"] += 1
        if len(listed) < MAX_LISTED:
            owner = (sessions.get(f.get("session_id")) or {}).get("owner")
            listed.append({
                "file_id": f["_id"], "name": f.get("name"), "type": kind, "content_type": f.get("content_type"),
                "size": f.get("size") or 0, "pages_read": f.get("pages_read") or 0, "page_count": f.get("page_count") or 0,
                "text_pages": texts, "image_pages": len(sources) - texts, "uploaded_at": f.get("created_at"),
                "session_id": f.get("session_id"), "owner": owner, "owner_role": roles.get(owner),
                "documents": sorted({p["document"] for p in parts if p["document"]}),
                "ai_classified": any(p["document"] and p.get("by") == "ai" for p in parts),
                "duplicate": hashes.get(f.get("sha256"), 0) > 1,
            })

    total_bytes = sum(f.get("size") or 0 for f in files)
    # Who set each part's document: "ai" (the classification agent, above its confidence threshold) or "user"
    # (the RM chose it, or changed the AI's choice).
    by_of = [{p.get("by") for p in docs_by_session.get(f.get("session_id"), {}).get(f["_id"], []) if p["document"]}
             for f in files]
    ai_classified = sum(1 for b in by_of if "ai" in b)
    set_by_hand = sum(1 for b in by_of if "ai" not in b and "user" in b)
    largest = max(files, key=lambda f: f.get("size") or 0, default=None)
    return {
        "days": days, "since": since, "truncated": len(files) == MAX_FILES,
        "totals": {
            "files": len(files), "sessions": len({f.get("session_id") for f in files}), "bytes": total_bytes,
            "average_bytes": total_bytes / len(files) if files else None,
            "pages": text_pages + image_pages, "text_pages": text_pages, "image_pages": image_pages,
            "duplicates": sum(n - 1 for n in hashes.values() if n > 1),
            "ai_classified_files": ai_classified,  # at least one part classified by the AI
            "not_ai_classified_files": len(files) - ai_classified,  # the AI classified none of it
            "set_by_hand_files": set_by_hand,  # of those, the RM then chose the document type
            "largest": {"name": largest.get("name"), "bytes": largest.get("size") or 0} if largest else None,
        },
        "by_type": sorted(({"type": k, **v} for k, v in by_type.items()), key=lambda r: -r["files"]),
        "by_document": [{"document": d, "parts": n} for d, n in by_document.most_common()],
        "files": listed,
    }


# ---------- one file ----------
FILE_MARKER = "DOCUMENT (file name: {name})"  # how services.pages.content_parts names a file in a prompt
READING_AGENTS = ("classification", "extraction")


def _calls_reading(session_id: str, name: str) -> list[dict[str, Any]]:
    """The classification and extraction calls of the session whose prompt holds this file, oldest first.
    Matched by the file-name line every document prompt starts with; calls of a deleted conversation have
    their prompts cleared, so they no longer match."""
    from app.observability.report import _outcome, latency_fields  # the same fields as the other call lists
    from app.observability.sessions import CALL_FIELDS

    marker = FILE_MARKER.format(name=name)
    docs = collection(LLM_CALLS).find({"session_id": session_id, "agent": {"$in": list(READING_AGENTS)},
                                       "prompt.content": {"$regex": "^" + re.escape(marker) + "$", "$options": "m"}},
                                      CALL_FIELDS).sort("at", 1)
    out = []
    for c in docs:
        rname, code = _outcome(c)
        out.append({**{k: v for k, v in c.items() if k != "_id"}, **latency_fields(c), "id": str(c["_id"]),
                    "response_name": rname, "status_code": code})
    return out


def file_detail(file_id: str) -> dict[str, Any] | None:
    """One uploaded file: its record, who uploaded it, how its pages were classified, and the model calls
    that classified and read it."""
    f = collection(FILES).find_one({"_id": file_id}, FILE_FIELDS)
    if not f:
        return None
    session = _sessions([f["session_id"]]).get(f["session_id"]) if f.get("session_id") else None
    owner = (session or {}).get("owner")
    role = (collection(USERS).find_one({"_id": owner}, {"role": 1}) or {}).get("role") if owner else None
    state = (session or {}).get("state") or {}
    names = {d.get("doc_id"): d.get("name") for d in state.get("required_documents") or []}
    segments = [{
        "segment": a.get("segment"), "pages": a.get("pages") or [],
        "suggested": names.get(a.get("suggested"), a.get("suggested")) if a.get("suggested") else None,
        "confidence": a.get("confidence"),
        "document": names.get(a.get("doc_id"), a.get("doc_id")) if a.get("doc_id") else None, "by": a.get("by"),
    } for a in state.get("assignments") or [] if a.get("file_id") == file_id]
    sources = f.get("page_sources") or []
    copies = collection(FILES).count_documents({"sha256": f.get("sha256"), "_id": {"$ne": file_id}}) if f.get("sha256") else 0
    return {
        "file_id": file_id, "name": f.get("name"),
        "type": "PDF" if f.get("kind") == "pdf" else "Image" if f.get("kind") == "image" else (f.get("kind") or "Other"),
        "content_type": f.get("content_type"), "size": f.get("size") or 0, "sha256": f.get("sha256"),
        "page_count": f.get("page_count") or 0, "pages_read": f.get("pages_read") or 0,
        "pages": [{"page": i + 1, "source": s} for i, s in enumerate(sources)],
        "uploaded_at": f.get("created_at"), "session_id": f.get("session_id"), "owner": owner, "owner_role": role,
        "copies": copies, "segments": segments,
        "ai_classified": any(s["document"] and s["by"] == "ai" for s in segments),
        "calls": _calls_reading(f["session_id"], f.get("name") or "") if f.get("session_id") else [],
    }
