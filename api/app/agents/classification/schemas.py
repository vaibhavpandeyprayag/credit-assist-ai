"""Runtime schema: one {page, doc_id, confidence} per page; doc_id is one of the compiled doc_ids or 'unknown'."""
from typing import Any

UNKNOWN = "unknown"


def page_labels_schema(doc_ids: list[str]) -> dict[str, Any]:
    page = {"type": "object", "additionalProperties": False, "required": ["page", "doc_id", "confidence"],
            "properties": {"page": {"type": "integer", "description": "page number from the page header"},
                           "doc_id": {"type": "string", "enum": [*doc_ids, UNKNOWN]},
                           "confidence": {"type": "number", "description": "0 to 1"}}}
    return {"type": "object", "additionalProperties": False, "required": ["pages"],
            "properties": {"pages": {"type": "array", "items": page}}}
