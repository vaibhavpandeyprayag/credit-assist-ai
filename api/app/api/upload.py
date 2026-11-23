"""POST /api/upload: multipart `session_id` and one or more `files`; returns the stored file records.

Files that cannot be stored are listed in `errors` with a message saying what to do."""
from __future__ import annotations

import asyncio
import logging
import re

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.api.auth import own_session, require_role
from app.services import files

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["upload"])
MAX_FILES = 20
SESSION = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


@router.post("/upload")
async def upload(session_id: str = Form(...), files_: list[UploadFile] = File(..., alias="files"),
                 user: dict[str, Any] = Depends(require_role("rm"))) -> dict:
    if not SESSION.match(session_id):
        raise HTTPException(422, "Invalid session.")
    await asyncio.to_thread(own_session, session_id, user)
    if len(files_) > MAX_FILES:
        raise HTTPException(422, f"Please upload at most {MAX_FILES} files at a time.")
    stored, errors = [], []
    for f in files_:
        data = await f.read(files.MAX_FILE_MB * files.MB + 1)
        try:
            record = await asyncio.to_thread(files.store, session_id, f.filename or "upload", data)
            stored.append(files.public(record))
        except files.UploadError as e:
            errors.append({"name": f.filename, "message": str(e)})
        except Exception:
            log.exception("Upload failed for %s", f.filename)
            errors.append({"name": f.filename, "message": f"{f.filename} could not be saved. Please try again."})
    return {"files": stored, "errors": errors}
