from typing import Any

from pydantic import BaseModel, Field


class Chunk(BaseModel):
    """A pre-made piece of a document. Chunking itself happens outside this module."""

    id: str  # stable unique id, re-ingesting the same id overwrites
    text: str
    source: str  # document name, used in citations
    section: str | None = None  # clause / heading, used in citations
    page: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)  # filterable fields live here


class RetrievedChunk(Chunk):
    score: float  # fusion score (higher is better)


class Citation(BaseModel):
    """Points at a chunk; the text itself is fetched by chunk_id when needed.
    Unknown fields (e.g. `snippet` in older saved data) are ignored."""

    ref: int  # the [n] number used in the answer text
    chunk_id: str
    source: str  # label fields, so a source can be shown without fetching the chunk
    section: str | None = None
    page: int | None = None


class Turn(BaseModel):
    """One earlier question/answer pair, used as conversation memory."""

    question: str
    answer: str


class RagAnswer(BaseModel):
    answer: str
    found: bool  # False = nothing relevant, answer is the not-found message
    citations: list[Citation] = Field(default_factory=list)
