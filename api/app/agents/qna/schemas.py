from typing import Literal

from pydantic import BaseModel, Field

from app.rag.models import Citation


class StandaloneQuestion(BaseModel):
    query: str = Field(description="The question rewritten to be understandable without the conversation.")


class DecisionIntent(BaseModel):
    intent: Literal["question", "approve", "revert", "reject"] = Field(
        description="approve / revert / reject only when the underwriter instructs that decision now.")
    reason: str = Field(description="The underwriter's own stated reason, word for word; empty if none.")


class AllowIntent(BaseModel):
    allow: bool = Field(description="true only when the underwriter instructs to set, fill in, accept or let pass "
                                    "a value or check listed in OPEN CHECKS now")
    rule_id: str | None = Field(description="the id of that check from OPEN CHECKS, or null")
    note: str = Field(description="the underwriter's own words for it (any value they state included), copied; "
                                  "empty if none")


class OpenItemsIntent(BaseModel):
    scope: Literal["open_items", "specific", "other"] = Field(
        description="open_items: a general question about what is wrong, missing, open or to be checked across the "
                    "application; specific: about one particular check, rule, field, value or document; "
                    "other: anything else")


class GuideStep(BaseModel):
    """One step of the analysis guide, assessed on the application (the guide's own steps, e.g. HL-ANL-06)."""
    step_id: str = Field(description="the step's ID exactly as the guide writes it, e.g. HL-ANL-06")
    title: str = Field(description="the step's name in a few words, e.g. 'Bank statement conduct'")
    status: Literal["Pass", "Refer", "Fail", "Unknown"]
    reason: str = Field(description="one or two sentences: why, with the figures copied exactly from the data")
    todo: str = Field(description="for a step that is not Pass: what the Relationship Manager must provide or "
                                  "correct to clear it; empty for Pass")
    waivable: Literal["yes", "no", "not stated"] = Field(
        description="does the guide (or the bank policy it cites) let the underwriter waive this finding")


class GuideFindings(BaseModel):
    steps: list[GuideStep]


class ConfirmIntent(BaseModel):
    answer: Literal["confirm", "cancel", "other"] = Field(
        description="confirm: the message agrees to record the pending action now; cancel: it declines or "
                    "withdraws it; other: anything else (a question, a change request, a different topic)")


class QnaToken(BaseModel):
    kind: Literal["token"] = "token"
    text: str


class QnaResult(BaseModel):
    kind: Literal["result"] = "result"
    found: bool
    answer: str
    citations: list[Citation] = []
