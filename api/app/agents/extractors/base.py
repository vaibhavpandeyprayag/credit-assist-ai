"""What every extractor receives, plus small shared helpers."""
from dataclasses import dataclass, field
from typing import Any

from app.agents.models import FieldResult, FileResult, ReadFile, Upload
from app.agents.tools.pii import is_masked_field, mask


@dataclass
class ExtractContext:
    document: dict[str, Any]  # the product master's documents[] entry, including `extraction`
    uploads: list[Upload] = field(default_factory=list)
    files: list[ReadFile] = field(default_factory=list)  # uploads read into pages (llm / hybrid)
    value: Any = None  # value typed into the form (code mode)

    @property
    def spec(self) -> dict[str, Any]:
        return self.document["extraction"]

    @property
    def fields(self) -> list[dict[str, Any]]:
        return self.spec["fields"]


def blank(spec: dict[str, Any]) -> FieldResult:
    """An empty result for one spec field."""
    return FieldResult(
        key=spec["key"],
        label=spec["label"],
        type=spec["type"],
        min_confidence=spec.get("min_confidence", 0.8),
    )


def finish_file(rf: ReadFile, fields: list[FieldResult]) -> FileResult:
    for f in fields:
        if is_masked_field(f.key) and isinstance(f.value, str) and f.value:
            f.value = mask(f.value)  # never keep a full ID or account number
    return FileResult(
        name=rf.upload.name,
        pages=len(rf.pages),
        ocr_pages=[p.number for p in rf.pages if p.source == "ocr"],
        image_pages=[p.number for p in rf.pages if p.source == "text" and p.has_images],
        fields=fields,
    )


def failed_file(name: str, message: str, pages: int = 0) -> FileResult:
    return FileResult(name=name, pages=pages, error=message)
