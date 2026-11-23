from typing import Literal

from pydantic import BaseModel, Field

from app.rag.models import Citation


class StandaloneQuestion(BaseModel):
    query: str = Field(description="The question rewritten to be understandable without the conversation.")


class DecisionIntent(BaseModel):
    intent: Literal["question", "approve", "revert", "reject"] = Field(
        description="approve / revert / reject only when the underwriter instructs that decision now.")
    reason: str = Field(description="The underwriter's own stated reason, word for word; empty if none.")


class QnaToken(BaseModel):
    kind: Literal["token"] = "token"
    text: str


class QnaResult(BaseModel):
    kind: Literal["result"] = "result"
    found: bool
    answer: str
    citations: list[Citation] = []
