"""Uploaded files: bytes in GridFS (bucket "files"), metadata in the `files` collection, page reading,
and the on-disk cache of classification and extraction results keyed by file hash."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.config import CACHE_DIR, settings
from app.db import FILES, collection, gridfs
from app.services.pages import PageContent, UnreadableFile, read_pages

MB = 1024 * 1024
MAX_FILE_MB = 10
ACCEPT = {".pdf": ("pdf", "application/pdf", b"%PDF"), ".png": ("image", "image/png", b"\x89PNG"),
          ".jpg": ("image", "image/jpeg", b"\xff\xd8\xff"), ".jpeg": ("image", "image/jpeg", b"\xff\xd8\xff")}
CACHE_VERSION = "1"


class UploadError(ValueError):
    """A file the user should fix and upload again (message is shown as is)."""


def extension(name: str) -> str:
    return name[name.rfind("."):].lower() if "." in name else ""


def accepted_types() -> list[str]:
    return sorted(ACCEPT)


def store(session_id: str, name: str, data: bytes) -> dict[str, Any]:
    """Check, read pages, save bytes and metadata. Raises UploadError."""
    name = (name or "upload").strip()[:200] or "upload"
    ext = extension(name)
    if ext not in ACCEPT:
        raise UploadError(f"{name} is not a PDF, PNG or JPG file. Please upload one of those.")
    kind, content_type, magic = ACCEPT[ext]
    if not data:
        raise UploadError(f"{name} is empty. Please choose the file again.")
    if len(data) > MAX_FILE_MB * MB:
        raise UploadError(f"{name} is larger than {MAX_FILE_MB} MB. Please upload a smaller copy.")
    if not data.startswith(magic):
        raise UploadError(f"{name} does not look like a valid {ext[1:].upper()} file. Please upload it again.")
    try:
        pages, total = read_pages(data, kind)
    except UnreadableFile as e:
        raise UploadError(f"{name}: {e} Please upload a readable copy.") from None
    if not pages:
        raise UploadError(f"{name} has no pages. Please upload it again.")
    sha = hashlib.sha256(data).hexdigest()
    file_id = uuid.uuid4().hex
    gridfs_id = gridfs().upload_from_stream(name, data, metadata={"session_id": session_id, "sha256": sha})
    record = {"_id": file_id, "session_id": session_id, "name": name, "size": len(data), "kind": kind,
              "content_type": content_type, "sha256": sha, "gridfs_id": gridfs_id, "page_count": total,
              "pages_read": len(pages), "page_sources": [p.source for p in pages],
              "created_at": datetime.now(timezone.utc)}
    try:
        collection(FILES).insert_one(record)
    except Exception:
        gridfs().delete(gridfs_id)
        raise
    return record


def public(record: dict[str, Any]) -> dict[str, Any]:
    return {"file_id": record["_id"], "name": record["name"], "size": record["size"], "pages": record["pages_read"],
            "content_type": record["content_type"], "sha256": record["sha256"]}


def get(file_id: str, session_id: str | None = None) -> dict[str, Any] | None:
    query: dict[str, Any] = {"_id": file_id}
    if session_id:
        query["session_id"] = session_id
    return collection(FILES).find_one(query)


def data(record: dict[str, Any]) -> bytes:
    return gridfs().open_download_stream(record["gridfs_id"]).read()


def pages(record: dict[str, Any], wanted: list[int] | None = None) -> list[PageContent]:
    got, _ = read_pages(data(record), record["kind"])
    return [p for p in got if not wanted or p.number in wanted]


def page_text(pages_: list[PageContent]) -> dict[int, str]:
    return {p.number: p.text for p in pages_ if p.source == "text"}


# ---------- result cache (classification / extraction), by file hash ----------
def _cache_path(kind: str, file_sha: str, parts: Any) -> Any:
    key = hashlib.sha256(json.dumps([CACHE_VERSION, settings.openai_model, kind, file_sha, parts], sort_keys=True,
                                    default=str).encode()).hexdigest()
    return CACHE_DIR / "documents" / kind / f"{key}.json"


def cache_get(kind: str, file_sha: str, parts: Any) -> Any | None:
    path = _cache_path(kind, file_sha, parts)
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return None
    return None


def cache_put(kind: str, file_sha: str, parts: Any, value: Any) -> None:
    path = _cache_path(kind, file_sha, parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, default=str), encoding="utf-8")
