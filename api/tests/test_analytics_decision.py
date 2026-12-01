"""Approve / revert / reject from the analytics chat: a request only produces a confirmation card; only the
Confirm action records the decision."""
import asyncio

import pytest

from app.agents.orchestrator import analytics as flow
from app.agents.qna import analytics as qna
from app.agents.qna.schemas import DecisionIntent
from app.services import application

UW = {"username": "uw1", "name": "Uma Underwriter", "role": "uw"}
APP = {"number": "APP-20261120-AAAAA", "status": application.STATUS_SUBMITTED}


def events(gen):
    async def collect():
        return [e async for e in gen]
    return asyncio.run(collect())


@pytest.fixture
def recorded(monkeypatch):
    calls = []

    def decide(number, decision, reason, user, **_):  # issues / waived: see services/application.decide
        calls.append((number, decision, reason, user["username"]))
        return {"status": application.DECISIONS[decision][1]}

    monkeypatch.setattr(application, "decide", decide)
    return calls


def test_a_decision_request_asks_to_confirm_and_records_nothing(monkeypatch, recorded):
    async def intent(_m, _h):
        return DecisionIntent(intent="revert", reason="upload 6 months of bank statements")
    monkeypatch.setattr(qna, "decision_intent", intent)
    out = events(flow.run(APP, "Revert it, upload 6 months of bank statements", [], UW))
    card = next(d["block"] for e, d in out if e == "block" and d["block"]["type"] == "decision")
    assert card["decision"] == "revert" and card["reason"] == "upload 6 months of bank statements"
    assert card["drafted"] is False and card["reason_required"] is True
    assert recorded == [] and not any(e == "decided" for e, _ in out)


def test_without_a_reason_the_card_carries_an_ai_draft(monkeypatch, recorded):
    async def intent(_m, _h):
        return DecisionIntent(intent="reject", reason="")

    async def draft(app, decision, note=""):
        return f"- draft for {decision}"
    monkeypatch.setattr(qna, "decision_intent", intent)
    monkeypatch.setattr(qna, "draft_decision_reason", draft)
    out = events(flow.run(APP, "Reject this application", [], UW))
    card = next(d["block"] for e, d in out if e == "block" and d["block"]["type"] == "decision")
    assert card["reason"] == "- draft for reject" and card["drafted"] is True
    assert recorded == []


def test_confirm_records_the_decision_and_signals_it(recorded):
    action = {"type": "confirm_decision", "decision": "reject", "reason": "HL-ELG-13 failed."}
    out = events(flow.run(APP, "", [], UW, action))
    assert recorded == [("APP-20261120-AAAAA", "reject", "HL-ELG-13 failed.", "uw1")]
    assert ("decided", {"status": application.STATUS_REJECTED, "decision": "reject"}) in out


def test_cancel_records_nothing(recorded):
    out = events(flow.run(APP, "", [], UW, {"type": "cancel_decision"}))
    assert recorded == [] and "Nothing was recorded" in "".join(d.get("delta", "") for _, d in out)


def test_an_already_decided_application_gets_no_card(monkeypatch, recorded):
    async def intent(_m, _h):
        return DecisionIntent(intent="approve", reason="")
    monkeypatch.setattr(qna, "decision_intent", intent)
    out = events(flow.run({**APP, "status": application.STATUS_APPROVED}, "Approve it", [], UW))
    assert not any(e == "block" for e, _ in out)
    assert "already" in "".join(d.get("delta", "") for _, d in out)


def test_ordinary_questions_skip_the_classifier():
    r = asyncio.run(qna.decision_intent("Summarize the application", []))
    assert r.intent == "question"
