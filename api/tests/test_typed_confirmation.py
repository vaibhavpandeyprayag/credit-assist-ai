"""A typed reply to a pending confirmation card: a clear yes (read by the LLM) confirms it, a no cancels it,
anything else is answered normally and records nothing."""
import asyncio

import pytest

from app.agents.orchestrator import analytics as chat
from app.services import application

UW = {"username": "uw1", "name": "Meera Iyer", "role": "uw"}
APP = {"number": "APP-20000101-TEST1", "status": application.STATUS_SUBMITTED, "eligibility_result": {"results": []}}
PENDING = {"type": "decision", "decision": "approve", "reason": "Meets policy.", "rule_id": "", "note": ""}


def run(monkeypatch, reply: str, answer: str) -> tuple[list, dict]:
    recorded: dict = {}

    async def intent(message, pending):
        assert message == reply and pending == PENDING
        return answer

    def decide(number, decision, reason, user, **_):  # issues / waived: see services/application.decide
        recorded.update(number=number, decision=decision, reason=reason)
        return {**APP, "status": application.STATUS_APPROVED}

    async def question(message, history):
        from app.agents.qna.schemas import DecisionIntent
        return DecisionIntent(intent="question", reason="")

    async def no_allow(app, message, history):
        from app.agents.qna.schemas import AllowIntent
        return AllowIntent(allow=False, rule_id=None, note="")

    async def answer_text(app, q, history):
        from app.agents.qna.schemas import QnaToken
        yield QnaToken(text="An answer.")

    monkeypatch.setattr(chat.analytics, "confirmation_intent", intent)
    monkeypatch.setattr(application, "decide", decide)
    monkeypatch.setattr(chat.analytics, "decision_intent", question)
    monkeypatch.setattr(chat.analytics, "allow_intent", no_allow)
    monkeypatch.setattr(chat.analytics, "answer", answer_text)

    async def go():
        return [e async for e in chat.run(APP, reply, [], UW, None, PENDING)]
    return asyncio.run(go()), recorded


def text(events) -> str:
    return "".join(d.get("delta", "") for k, d in events if k == "token")


@pytest.mark.parametrize("reply", ["Yes.", "ok go ahead"])
def test_typed_yes_records_the_pending_decision(monkeypatch, reply):
    events, recorded = run(monkeypatch, reply, "confirm")
    assert recorded == {"number": APP["number"], "decision": "approve", "reason": "Meets policy."}
    assert ("decided", {"status": application.STATUS_APPROVED, "decision": "approve"}) in events
    assert "approved" in text(events)


def test_typed_no_cancels(monkeypatch):
    events, recorded = run(monkeypatch, "No, not yet", "cancel")
    assert not recorded and "Cancelled" in text(events)


def test_other_reply_is_answered_and_records_nothing(monkeypatch):
    events, recorded = run(monkeypatch, "Why is FOIR 27%?", "other")
    assert not recorded and text(events) == "An answer."
