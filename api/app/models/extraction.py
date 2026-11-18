"""Extraction specs: what to pull out of each product document, and how.

Stored on the product master as `documents[].extraction` plus a top-level
`db_lookups` list (values fetched from mock data sources, never extracted).
Every extracted value is returned with its confidence, page and source snippet.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ExtractionMode = Literal["llm", "code", "hybrid", "none"]
FieldType = Literal["string", "number", "date", "boolean", "enum", "array", "object"]

SNAKE_CASE = r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Validation(_Strict):
    pattern: str | None = None  # regex the whole value must match
    min: float | None = None
    max: float | None = None
    rule: str | None = None  # plain-language check that code applies (cross-field, conditional)

    @model_validator(mode="after")
    def _check(self) -> "Validation":
        if self.pattern:
            try:
                re.compile(self.pattern)
            except re.error as e:
                raise ValueError(f"invalid pattern ({e})") from None
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min is greater than max")
        return self


class ExtractionField(_Strict):
    key: str = Field(pattern=SNAKE_CASE)
    label: str = Field(min_length=1)
    type: FieldType
    required: bool
    description: str = Field(min_length=1)  # one-line instruction to the extractor
    format: str | None = None
    enum_values: list[str] | None = None
    validation: Validation | None = None
    min_confidence: float = Field(default=0.8, ge=0, le=1)
    pii: bool = False  # mask before any LLM call
    fields: list["ExtractionField"] | None = None  # columns of an array row / members of an object

    @model_validator(mode="after")
    def _check(self) -> "ExtractionField":
        if "\n" in self.description:
            raise ValueError(f"{self.key}: description must be one line")
        if (self.type == "enum") != bool(self.enum_values):
            raise ValueError(f"{self.key}: enum_values are required for enum fields and only for them")
        if (self.type in ("array", "object")) != bool(self.fields):
            raise ValueError(f"{self.key}: nested fields are required for array/object fields and only for them")
        _unique(self.fields or [], self.key)
        return self


class ExtractionSpec(_Strict):
    mode: ExtractionMode
    notes: str = Field(min_length=1)
    fields: list[ExtractionField]

    @model_validator(mode="after")
    def _check(self) -> "ExtractionSpec":
        if self.mode == "none" and self.fields:
            raise ValueError("mode 'none' extracts no fields")
        if self.mode != "none" and not self.fields:
            raise ValueError(f"mode '{self.mode}' needs at least one field")
        _unique(self.fields, "document")
        return self


class DbLookup(_Strict):
    key: str = Field(pattern=SNAKE_CASE)
    label: str = Field(min_length=1)
    source_collection: str = Field(min_length=1)


def _unique(fields: list[ExtractionField], where: str) -> None:
    keys = [f.key for f in fields]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise ValueError(f"{where}: duplicate field keys {dupes}")


def all_field_keys(fields: list[ExtractionField]) -> set[str]:
    """Every field key, including nested ones."""
    keys: set[str] = set()
    for f in fields:
        keys.add(f.key)
        keys |= all_field_keys(f.fields or [])
    return keys
