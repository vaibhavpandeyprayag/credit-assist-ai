import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from rag import Chunk, RagAnswer, RagPipeline, RetrievedChunk, Turn

from app.security import get_current_user, require_roles

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/rag", tags=["rag"])

# Asking questions: any signed-in user. Changing the index: Admin only.
SIGNED_IN = [Depends(get_current_user)]
ADMIN_ONLY = [Depends(require_roles("Admin"))]

_pipeline: RagPipeline | None = None


def get_pipeline() -> RagPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = RagPipeline()
    return _pipeline


class IngestRequest(BaseModel):
    chunks: list[Chunk]


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    filters: dict[str, Any] | None = None


class ChunkPreview(BaseModel):
    id: str
    text: str
    source: str
    section: str | None = None
    page: int | None = None


class AnswerRequest(QueryRequest):
    # Earlier turns, oldest first. The pipeline uses only the last RAG_HISTORY_MAX_TURNS.
    history: list[Turn] = Field(default_factory=list, max_length=20)


def _fail(action: str, err: Exception) -> HTTPException:
    log.exception("RAG %s failed", action)
    return HTTPException(502, f"RAG {action} failed: {type(err).__name__}")


@router.post("/indexes", dependencies=ADMIN_ONLY)
def create_indexes() -> dict[str, str]:
    try:
        get_pipeline().ensure_indexes()
    except Exception as e:
        raise _fail("index creation", e) from e
    return {"status": "requested"}


@router.post("/ingest", dependencies=ADMIN_ONLY)
def ingest(body: IngestRequest) -> dict[str, int]:
    try:
        return {"ingested": get_pipeline().ingest(body.chunks)}
    except Exception as e:
        raise _fail("ingest", e) from e


@router.post("/search", response_model=list[RetrievedChunk], dependencies=SIGNED_IN)
def search(body: QueryRequest) -> list[RetrievedChunk]:
    try:
        return get_pipeline().retrieve(body.query, body.filters)
    except Exception as e:
        raise _fail("search", e) from e


@router.post("/answer", response_model=RagAnswer, dependencies=SIGNED_IN)
def answer(body: AnswerRequest) -> RagAnswer:
    try:
        return get_pipeline().answer(body.query, body.filters, body.history)
    except Exception as e:
        raise _fail("answer", e) from e


@router.get("/chunks/{chunk_id}", response_model=ChunkPreview, dependencies=SIGNED_IN)
def get_chunk(chunk_id: str) -> ChunkPreview:
    """Text of one cited chunk, fetched when a source preview is opened."""
    try:
        chunk = get_pipeline().get_chunk(chunk_id)
    except Exception as e:
        raise _fail("chunk lookup", e) from e
    if chunk is None:
        raise HTTPException(404, "This passage is no longer in the index. It may have changed after a re-index.")
    return ChunkPreview(id=chunk.id, text=chunk.text, source=chunk.source, section=chunk.section, page=chunk.page)
