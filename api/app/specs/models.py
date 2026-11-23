"""Typed specs compiled from policy chunks. Every item carries the chunk it was read from.

The LLM fills the *Draft* shapes (strict structured output); the compiler validates them and builds
these models. Nothing here is hardcoded per product: these are only the shapes.
"""
from typing import Literal

from pydantic import BaseModel, Field

DetailType = Literal["integer", "number", "amount", "date", "text", "enum"]
FieldType = Literal["integer", "number", "amount", "date", "month", "text", "enum"]


class Cited(BaseModel):
    source_chunk_id: str = Field(description="id of the policy passage this item was read from")


class Product(Cited):
    product_id: str = Field(description="short snake_case id derived from the name")
    name: str
    description: str = Field(description="one plain-English sentence about the product")


class Category(Cited):
    name: str
    definition: str


class ApplicationDetail(Cited):
    key: str
    question: str
    type: DetailType
    allowed_values: list[str] = Field(description="for enum: the allowed answers; otherwise empty")
    min_value: float | None = Field(description="lowest allowed number, if the policy states one")
    max_value: float | None = Field(description="highest allowed number, if the policy states one")
    asked_when: str = Field(description="expression over earlier detail keys; 'true' to always ask")


class Aggregate(BaseModel):
    """How code computes a bank-statement field from the transaction rows."""
    op: Literal["sum", "monthly_average", "count", "last", "average", "max", "min", "days_covered",
                "months_covered", "daily_balance_sum", "daily_balance_average", "recurring_debit"]
    column: Literal["credit", "debit", "balance", "none"]
    label: str | None = Field(description="narration label the rows must have (snake_case), or null for all rows")
    window_days: int | None = Field(description="only rows in the last N days of the statement, or null")


class NarrationLabel(BaseModel):
    name: str = Field(description="snake_case label")
    description: str
    keywords: list[str] = Field(description="lowercase words that identify the label in a narration")


class FieldSpec(Cited):
    key: str
    description: str
    type: FieldType
    format: str
    purpose: str
    allowed_values: list[str]
    aggregate: Aggregate | None = Field(description="set only for numeric summaries over statement transactions")


class DocumentSpec(Cited):
    doc_id: str
    name: str
    required_for: list[str] = Field(description="category names, or ['All categories']")
    validity: str
    condition: str = Field(description="expression over application detail keys; 'true' when unconditional")
    hint: str = Field(description="how to recognise this document on a page")
    fields: list[FieldSpec] = Field(default_factory=list)
    narration_labels: list[NarrationLabel] = Field(default_factory=list)

    @property
    def is_statement(self) -> bool:
        return any(f.aggregate for f in self.fields)


class ExternalField(Cited):
    key: str
    source: str
    description: str
    type: FieldType


class CrossCheck(Cited):
    check_id: str
    fields: list[str]
    tolerance: str
    condition: str = Field(description="expression that is true when the check passes")
    outcome: Literal["Fail", "Refer"]


class Metric(Cited):
    key: str
    formula: str
    inputs: list[str]
    unit: str
    rounding: int | None = Field(description="decimal places, or null")


class SlabRow(BaseModel):
    lower: float | None
    upper: float | None
    lower_inclusive: bool
    upper_inclusive: bool
    match: str | None = Field(description="for a text slab (e.g. a grade): the value that selects this row")
    value: float | str


class SlabTable(Cited):
    key: str = Field(description="snake_case table key used in slab(table_key, value)")
    name: str
    output_key: str = Field(description="the key this slab supplies")
    input_key: str = Field(description="the key looked up in the slab")
    rows: list[SlabRow]


class Rule(Cited):
    rule_id: str
    text: str
    condition: str = Field(description="expression that is true when the rule passes")
    outcome: Literal["Fail", "Refer"]
    waivable: bool


class ProductSpec(BaseModel):
    """Everything compiled for one (product, category)."""
    corpus_hash: str
    product: Product
    category: Category
    details: list[ApplicationDetail]
    documents: list[DocumentSpec]
    external_fields: list[ExternalField]
    cross_checks: list[CrossCheck]
    metrics: list[Metric]
    slabs: list[SlabTable]
    rules: list[Rule]
    chunks: dict[str, dict] = Field(default_factory=dict, description="chunk id -> {source, section, page}")
    dropped: list[str] = Field(default_factory=list, description="items dropped by validation, for the log")
    implied: dict[str, str] = Field(default_factory=dict, description="detail answers fixed by the category")
    not_applicable_fields: list[FieldSpec] = Field(
        default_factory=list, description="fields of this product's documents that this category does not provide")

    def citation(self, chunk_id: str) -> dict:
        c = self.chunks.get(chunk_id, {})
        return {"chunk_id": chunk_id, "source": c.get("source"), "section": c.get("section"), "page": c.get("page")}

    def document(self, doc_id: str) -> DocumentSpec | None:
        return next((d for d in self.documents if d.doc_id == doc_id), None)

    def slab_rows(self) -> dict[str, list[dict]]:
        return {s.key: [r.model_dump() for r in s.rows] for s in self.slabs}
