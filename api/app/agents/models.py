"""Data used inside the agents, and the results sent to the UI."""
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------- inputs and intermediate data (plain dataclasses, never serialised) ----------
@dataclass(frozen=True)
class Upload:
    name: str
    data: bytes
    kind: Literal["pdf", "image"]


@dataclass
class Cell:
    """Text on one line, separated from its neighbours by a wide gap (e.g. a table column)."""

    x0: float
    x1: float
    text: str
    confidence: float = 1.0

    @property
    def center(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class Line:
    y: float
    cells: list[Cell]

    @property
    def text(self) -> str:
        return "   ".join(c.text for c in self.cells)  # wide gaps kept, so columns stay readable


@dataclass
class Page:
    number: int
    source: Literal["text", "ocr"]  # PDF text layer, or local OCR
    lines: list[Line]
    confidence: float = 1.0  # mean OCR confidence (1.0 for the text layer)
    has_images: bool = False  # a text-layer page that also contains images (content OCR might find)

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


@dataclass
class ReadFile:
    upload: Upload
    pages: list[Page] = field(default_factory=list)
    total_pages: int = 0
    error: str | None = None


# ---------- results (sent to the UI) ----------
class FieldResult(BaseModel):
    key: str
    label: str
    type: str
    value: Any = None
    confidence: float | None = None
    page: int | None = None
    snippet: str | None = None
    min_confidence: float = 0.8
    applicable: bool = True  # False when the field belongs to another kind of document in this slot
    flags: list[str] = Field(default_factory=list)  # validation problems, for human review


class Check(BaseModel):
    key: str
    label: str
    passed: bool
    detail: str


class FileResult(BaseModel):
    name: str
    pages: int = 0  # pages read
    ocr_pages: list[int] = Field(default_factory=list)
    image_pages: list[int] = Field(default_factory=list)  # read from the text layer, but also hold images
    fields: list[FieldResult] = Field(default_factory=list)
    checks: list[Check] = Field(default_factory=list)
    error: str | None = None


DocumentStatus = Literal["extracted", "needs_review", "missing", "skipped", "not_configured", "error"]


class DocumentResult(BaseModel):
    key: str
    label: str
    mode: str | None = None
    status: DocumentStatus
    message: str | None = None
    files: list[FileResult] = Field(default_factory=list)
    attempt: int = 1
