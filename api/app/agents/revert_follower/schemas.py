from typing import Literal

from pydantic import BaseModel, Field

ItemType = Literal["amount", "number", "integer", "percent", "date", "text", "enum"]


class RequestItem(BaseModel):
    id: str = Field(description="short snake_case id, unique in the list")
    label: str = Field(description="what to ask the Relationship Manager for, in a few words")
    kind: Literal["value", "document"] = Field(description="value: a fact to type or read from a document; "
                                                           "document: a file the underwriter wants to see")
    type: ItemType = Field(description="the value's type (text for a document)")
    key: str | None = Field(description="the CATALOG key when the value is exactly that application field, "
                                        "otherwise null")
    allowed_values: list[str] = Field(description="for enum: the allowed answers; otherwise empty")
    asked_because: str = Field(description="the words of the underwriter's remark this item answers, copied")
    rule_ids: list[str] = Field(description="ids of the UNKNOWN CHECKS this item helps resolve (may be empty)")


class RevertPlan(BaseModel):
    items: list[RequestItem]


class Answer(BaseModel):
    id: str
    value: str = Field(description="the value exactly as the message states it, numbers and units unchanged")


class MessageAnswers(BaseModel):
    answers: list[Answer]
    submit: bool = Field(description="true only when the message asks to submit or resubmit the application now")


class DocumentValue(BaseModel):
    id: str
    value: str | None
    source_page: int | None
    source_snippet: str | None
    confidence: float


class DocumentReading(BaseModel):
    document_items: list[str] = Field(description="ids of the requested documents this file is (may be empty)")
    values: list[DocumentValue]
