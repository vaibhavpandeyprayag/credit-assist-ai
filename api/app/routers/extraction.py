"""POST /api/extraction/{product_code}: run the Document Agent on the uploaded documents.

Multipart form:
    file:<document key>   one part per file (repeat for several files)
    values                JSON object of typed form values, e.g. {"pan": "ABCDE1234F"}

Streams newline-delimited JSON events while the agents work:
    {"type": "queued", "keys": [...]}            documents being extracted
    {"type": "result", "key": ..., "result": {}} one document finished
    {"type": "retry",  "keys": [...]}            Orchestrator sent documents back with OCR
    {"type": "done",   "trace": [...]}           all finished (plus the agent trace)
    {"type": "error",  "message": ...}           the run stopped

Uploads are only held in memory for the run; nothing is stored.
"""
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from starlette.datastructures import UploadFile

from app.agents.models import Upload
from app.agents.orchestrator import stream_extraction
from app.config import settings
from app.db import get_db
from app.security import get_current_user

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/extraction", tags=["extraction"], dependencies=[Depends(get_current_user)])

FILE_PREFIX = "file:"
SIGNATURES = {"pdf": (b"%PDF",), "image": (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")}
KIND_BY_EXTENSION = {".pdf": "pdf", ".png": "image", ".jpg": "image", ".jpeg": "image"}


def _bad(message: str) -> HTTPException:
    return HTTPException(422, message)


async def _read_uploads(form, docs: dict[str, dict[str, Any]]) -> dict[str, list[Upload]]:
    uploads: dict[str, list[Upload]] = {}
    total = 0
    for name, item in form.multi_items():
        if not name.startswith(FILE_PREFIX):
            continue
        key = name[len(FILE_PREFIX):]
        doc = docs.get(key)
        if doc is None or doc["type"] != "file":
            raise _bad(f"Unknown upload slot '{key}'.")
        if not isinstance(item, UploadFile):
            raise _bad(f"'{key}' must be a file.")
        filename = item.filename or "upload"
        ext = filename[filename.rfind("."):].lower() if "." in filename else ""
        if ext not in (doc.get("accept") or []) or ext not in KIND_BY_EXTENSION:
            raise _bad(f"{doc['label']}: {filename} is not an accepted file type ({', '.join(doc.get('accept') or [])}).")
        data = await item.read()
        if doc.get("max_size_mb") and len(data) > doc["max_size_mb"] * 1024 * 1024:
            raise _bad(f"{doc['label']}: {filename} is larger than {doc['max_size_mb']:g} MB.")
        kind = KIND_BY_EXTENSION[ext]
        if not data.startswith(SIGNATURES[kind]):
            raise _bad(f"{doc['label']}: {filename} is not a valid {ext[1:].upper()} file.")
        total += len(data)
        if total > settings.extraction_max_total_mb * 1024 * 1024:
            raise _bad(f"Uploads are larger than {settings.extraction_max_total_mb} MB in total.")
        uploads.setdefault(key, []).append(Upload(filename, data, kind))
    for key, files in uploads.items():
        limit = docs[key].get("max_files")
        if limit and len(files) > limit:
            raise _bad(f"{docs[key]['label']}: at most {limit} files.")
    return uploads


@router.post("/{product_code}")
async def run_extraction(product_code: str, request: Request) -> StreamingResponse:
    product = get_db()[settings.products_collection].find_one({"_id": product_code, "active": True})
    if not product:
        raise HTTPException(404, "Product not found.")
    docs = {d["key"]: d for d in product["documents"]}

    form = await request.form(max_files=100, max_fields=20)
    try:
        values = json.loads(form.get("values") or "{}")
    except json.JSONDecodeError:
        raise _bad("'values' must be a JSON object.") from None
    if not isinstance(values, dict):
        raise _bad("'values' must be a JSON object.")
    uploads = await _read_uploads(form, docs)

    def events():
        try:
            for event in stream_extraction(product, uploads, values):
                yield json.dumps(event, default=str) + "\n"
        except Exception:
            log.exception("Extraction run failed for %s", product_code)
            yield json.dumps({"type": "error", "message": "Extraction stopped unexpectedly. Try again."}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")
