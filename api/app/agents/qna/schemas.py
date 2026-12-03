from typing import Literal

from pydantic import BaseModel, Field

from app.rag.models import Citation


class StandaloneQuestion(BaseModel):
    query: str = Field(description="The question rewritten to be understandable without the conversation.")


class QnaToken(BaseModel):
    kind: Literal["token"] = "token"
    text: str


class QnaResult(BaseModel):
    kind: Literal["result"] = "result"
    found: bool
    answer: str
    citations: list[Citation] = []
