"""JSON Schemas built at runtime from a document's FieldSpecs (strict mode compatible)."""
from typing import Any

from app.specs.models import FieldSpec


def _nullable(schema: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [schema, {"type": "null"}]}


def _describe(f: FieldSpec) -> str:
    bits = [f"{f.description}.", f"Format: {f.format}." if f.format else ""]
    if f.type == "date":
        bits.append("Return the date as YYYY-MM-DD.")
    elif f.type == "month":
        bits.append("Return the month as YYYY-MM.")
    elif f.type in ("amount", "number", "integer"):
        bits.append("Return a plain number (no symbols or separators; convert lakh/crore).")
    if f.allowed_values:
        bits.append("One of: " + ", ".join(f.allowed_values) + ".")
    bits.append("Return null if not found.")
    return " ".join(b for b in bits if b)


def _value(f: FieldSpec) -> dict[str, Any]:
    if f.type == "integer":
        return _nullable({"type": "integer"})
    if f.type in ("number", "amount"):
        return _nullable({"type": "number"})
    if f.type == "enum" and f.allowed_values:
        return _nullable({"type": "string", "enum": list(f.allowed_values)})
    return _nullable({"type": "string"})


def fields_schema(fields: list[FieldSpec]) -> dict[str, Any]:
    """Each field -> {value, confidence, source_page, source_snippet}; value nullable; all properties required."""
    def item(f: FieldSpec) -> dict[str, Any]:
        return {"type": "object", "description": _describe(f), "additionalProperties": False,
                "required": ["value", "confidence", "source_page", "source_snippet"],
                "properties": {
                    "value": _value(f),
                    "confidence": {"type": "number", "description": "0 to 1"},
                    "source_page": _nullable({"type": "integer", "description": "page number the value was read from"}),
                    "source_snippet": _nullable({"type": "string", "description":
                                                 "the exact text on the page the value was read from, at most 120 "
                                                 "characters. Return null if not found."}),
                }}

    return {"type": "object", "additionalProperties": False, "required": [f.key for f in fields],
            "properties": {f.key: item(f) for f in fields}}


def narration_schema(labels: list[str]) -> dict[str, Any]:
    row = {"type": "object", "additionalProperties": False, "required": ["index", "label"],
           "properties": {"index": {"type": "integer"}, "label": {"type": "string", "enum": [*labels, "other"]}}}
    return {"type": "object", "additionalProperties": False, "required": ["rows"],
            "properties": {"rows": {"type": "array", "items": row}}}
