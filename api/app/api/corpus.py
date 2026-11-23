"""Re-indexing the policy corpora.

    POST /api/corpus/reindex            delete every bank-policy chunk, then index all PDFs in POLICY_DIR again
    POST /api/corpus/analysis/reindex   the same for the analysis guides in ANALYSIS_POLICY_DIR (Underwriters only)

Chat sessions and submitted applications are kept. Compiled specs are keyed by the bank-policy corpus hash, so
changed policies are compiled again on next use; unchanged PDFs keep their cached specs. The analysis guides
live in their own collection, so re-indexing them never touches the bank-policy index or the compiled specs.
"""
import asyncio
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from app import llm
from app.api.auth import current_user, require_role
from app.config import settings
from app.rag import ingest
from app.specs import compiler

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/corpus", tags=["corpus"], dependencies=[Depends(current_user)])
_running = asyncio.Lock()
_analysis_running = asyncio.Lock()


async def _run(lock: asyncio.Lock, job: Callable[[], Awaitable[dict]], folder: Path) -> dict:
    if lock.locked():
        raise HTTPException(409, "A re-index is already running. Please wait for it to finish.")
    async with lock:
        try:
            result = await job()
        except FileNotFoundError as e:
            raise HTTPException(404, f"No policy PDFs found in {folder.name}.") from e
        except llm.LLMError as e:
            log.exception("Re-index failed while embedding")
            raise HTTPException(429, "The embedding service did not accept the request (it may be over its "
                                     "quota). The existing index is unchanged; please try again later.") from e
        except Exception as e:
            log.exception("Re-index failed")
            raise HTTPException(502, "Re-index failed. Please try again; the server log has the details.") from e
        return {**result, "folder": folder.name}


@router.post("/reindex")
async def reindex() -> dict:
    result = await _run(_running, ingest.reindex, settings.policy_path)
    compiler.clear_memory()  # products, categories and specs follow the new corpus hash
    return result


@router.post("/analysis/reindex", dependencies=[Depends(require_role("uw"))])
async def reindex_analysis() -> dict:
    return await _run(_analysis_running, ingest.reindex_analysis, settings.analysis_policy_path)
