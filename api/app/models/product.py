"""Product master: loan products, the loan details to ask for, and the documents needed.

The New Application form shows `loan_fields` first, then `documents`. Both use the
same field shape; the field's `type` tells the form which control to show:

    text     single-line input (optional regex `pattern`, `uppercase`, `max_length`)
    number   numeric input (optional `min` / `max`, `integer`, `unit` e.g. "INR" or "years")
    date     date picker
    select   dropdown (`options` required)
    boolean  checkbox, e.g. a consent or declaration (required = must be ticked)
    file     upload (`accept` extensions required; optional `max_files`, `max_size_mb`)
"""
import re
from typing import Literal

from pydantic import BaseModel, Field, model_validator

DocumentType = Literal["text", "number", "date", "select", "boolean", "file"]

KEY_PATTERN = r"^[a-z][a-z0-9_]*$"  # stable ids: product codes and document keys
EXTENSION = re.compile(r"^\.[a-z0-9]+$")


class SelectOption(BaseModel):
    value: str
    label: str


class ProductDocument(BaseModel):
    key: str = Field(pattern=KEY_PATTERN)
    label: str = Field(min_length=1)
    type: DocumentType
    group: str = Field(min_length=1)  # section heading on the form
    required: bool = True
    help: str | None = None
    placeholder: str | None = None
    # text
    pattern: str | None = None  # whole value must match; same syntax in Python and JavaScript
    pattern_message: str | None = None
    uppercase: bool | None = None
    max_length: int | None = Field(default=None, gt=0)
    # number
    min: float | None = None
    max: float | None = None
    integer: bool | None = None  # whole numbers only
    unit: str | None = None  # shown next to the input, e.g. "INR", "years"
    # select
    options: list[SelectOption] | None = None
    # file
    accept: list[str] | None = None  # extensions, e.g. [".pdf", ".jpg"]
    max_files: int | None = Field(default=None, gt=0)
    max_size_mb: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _check_type_settings(self) -> "ProductDocument":
        if self.type == "select" and not self.options:
            raise ValueError(f"{self.key}: a select needs options")
        if self.type == "file":
            if not self.accept:
                raise ValueError(f"{self.key}: a file upload needs accepted extensions")
            bad = [a for a in self.accept if not EXTENSION.match(a)]
            if bad:
                raise ValueError(f"{self.key}: extensions must look like '.pdf', got {bad}")
        if self.pattern:
            try:
                re.compile(self.pattern)  # fail at seed time, not in the browser
            except re.error as e:
                raise ValueError(f"{self.key}: invalid pattern ({e})") from None
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"{self.key}: min is greater than max")
        return self


APPLICANT_GROUP = "Applicant"

# Asked for every product, before its loan fields. Kept here rather than in each product's
# master record so every application carries the same applicant contact details.
APPLICANT_FIELDS: list[ProductDocument] = [
    ProductDocument(
        key="applicant_name", label="Applicant name", type="text", group=APPLICANT_GROUP,
        help="Full name as printed on the KYC document.", placeholder="e.g. Asha Rao", max_length=100,
        pattern=r"^[A-Za-z][A-Za-z .'\-]{1,99}$",
        pattern_message="Use letters, spaces, dots, apostrophes or hyphens (at least 2 characters).",
    ),
    ProductDocument(
        key="applicant_phone", label="Phone number", type="text", group=APPLICANT_GROUP,
        help="10-digit Indian mobile number, without +91 or a leading 0.", placeholder="9876543210", max_length=10,
        pattern=r"^[6-9][0-9]{9}$", pattern_message="Enter a 10-digit mobile number starting with 6, 7, 8 or 9.",
    ),
]


class ProductSummary(BaseModel):
    code: str
    name: str
    description: str | None = None
    loan_field_count: int = 0
    document_count: int


class Product(BaseModel):
    code: str = Field(pattern=KEY_PATTERN)  # stored as the MongoDB _id
    name: str = Field(min_length=1)
    description: str | None = None
    source: str | None = None  # policy clause the checklist comes from
    note: str | None = None  # shown above the form
    active: bool = True
    order: int = 0  # position in the product picker
    applicant_fields: list[ProductDocument] = Field(default_factory=lambda: list(APPLICANT_FIELDS))  # not stored per product
    loan_fields: list[ProductDocument] = Field(default_factory=list)  # asked before the documents
    documents: list[ProductDocument] = Field(min_length=1)

    @model_validator(mode="after")
    def _check(self) -> "Product":
        uploads = [f.key for f in [*self.applicant_fields, *self.loan_fields] if f.type == "file"]
        if uploads:
            raise ValueError(f"{self.code}: loan fields cannot be file uploads {uploads}")
        # One form: keys must be unique across applicant fields, loan fields and documents.
        keys = [f.key for f in [*self.applicant_fields, *self.loan_fields, *self.documents]]
        dupes = sorted({k for k in keys if keys.count(k) > 1})
        if dupes:
            raise ValueError(f"{self.code}: duplicate field keys {dupes}")
        return self
