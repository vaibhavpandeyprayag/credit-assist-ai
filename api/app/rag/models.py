"""Policy chunks (the existing Chunk model, reused) and retrieval results."""
from typing import Any

from pydantic import BaseModel, Field


class Chunk(BaseModel):
    id: str  # stable unique id; re-ingesting the same id overwrites
    text: str
    source: str  # document name, used in citations
    section: str | None = None
    page: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)  # doc_id, chunk_type, heading_path, ...


class RetrievedChunk(Chunk):
    score: float = 0.0  # reciprocal rank fusion score
    vector_score: float | None = None  # Atlas vectorSearchScore, (1 + cosine) / 2


class Citation(BaseModel):
    chunk_id: str
    source: str
    section: str | None = None
    page: int | None = None

    @classmethod
    def of(cls, c: Chunk) -> "Citation":
        return cls(chunk_id=c.id, source=c.source, section=c.section, page=c.page)
