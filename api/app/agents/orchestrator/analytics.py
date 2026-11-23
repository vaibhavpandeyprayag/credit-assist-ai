"""Entry point for the underwriter analytics chat (only the orchestrator imports agents).

The QnA agent answers questions about one submitted application from its saved data and the policy; this
module turns that into the same events the assistant chat streams. It also handles approve / revert /
reject asked for in the chat: the request is never recorded straight from the text. The chat replies with a
confirmation card (decision, editable reason, Confirm / Cancel), and only the Confirm action records the
decision, through the same service, status and history entry as the decision buttons.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.agents.qna import analytics
from app.agents.qna.schemas import QnaToken
from app.services import application

log = logging.getLogger(__name__)
Event = tuple[str, dict[str, Any]]

LABEL = {"approve": "Approve", "revert": "Revert to RM", "reject": "Reject"}
DONE = {"approve": "approved", "revert": "reverted to the Relationship Manager", "reject": "rejected"}


async def draft_decision_reason(app: dict[str, Any], decision: str, note: str = "") -> str:
    """An AI-drafted reason for the underwriter's decision; the underwriter edits it and records the decision."""
    return await analytics.draft_decision_reason(app, decision, note)


def _say(text: str) -> list[Event]:
    return [("message", {}), ("token", {"delta": text})]


async def _confirm_card(app: dict[str, Any], decision: str, reason: str, message: str) -> AsyncIterator[Event]:
    """Ask the underwriter to confirm: the stated reason, or an AI draft when none was given."""
    if app.get("status") != application.STATUS_SUBMITTED:
        for e in _say(f"This application is already **{app.get('status', 'decided').lower()}**, so it can't be "
                      f"decided again. Its history has the earlier decision."):
            yield e
        return
    drafted = not reason
    yield "message", {}
    if drafted:
        status_id = f"draft-{app['number']}-{decision}"
        yield "block", {"block": {"type": "status", "id": status_id, "state": "busy",
                                  "label": "Drafting a reason from the application and the policy"}}
        reason = await analytics.draft_decision_reason(app, decision, message)
        yield "block", {"block": {"type": "status", "id": status_id, "state": "done", "label": "Reason drafted"}}
    intro = (f"Please confirm: **{LABEL[decision]}** application {app['number']}. "
             + ("I drafted the reason below from the application and the policy; check and edit it. "
                if drafted else "Your reason is below; you can edit it. ")
             + ("The Relationship Manager will see it. " if decision != "approve" else "")
             + "Nothing is recorded until you confirm.")
    yield "token", {"delta": intro}
    yield "block", {"block": {"type": "decision", "decision": decision, "label": LABEL[decision], "reason": reason,
                              "drafted": drafted, "reason_required": decision in application.REASON_REQUIRED}}


async def _record(app: dict[str, Any], action: dict[str, Any], user: dict[str, Any]) -> AsyncIterator[Event]:
    decision = str(action.get("decision") or "")
    reason = str(action.get("reason") or "")[:2000]
    try:
        doc = await asyncio.to_thread(application.decide, app["number"], decision, reason, user)
    except application.DecisionError as e:
        for ev in _say(f"Nothing was recorded: {e}"):
            yield ev
        return
    log.info("%s: %s by %s (analytics chat)", app["number"], decision, user["username"])
    for ev in _say(f"Done. Application {app['number']} is **{DONE.get(decision, doc['status'])}**, and the decision "
                   "is in its history" + (" with your reason; the Relationship Manager can see both."
                                          if decision != "approve" else ".")):
        yield ev
    yield "decided", {"status": doc["status"], "decision": decision}


async def run(app: dict[str, Any], question: str, history: list[dict], user: dict[str, Any],
              action: dict[str, Any] | None = None) -> AsyncIterator[Event]:
    """(event, data) pairs: message, token..., block, why, decided."""
    kind = (action or {}).get("type")
    if kind == "confirm_decision":
        async for e in _record(app, action or {}, user):
            yield e
        return
    if kind == "cancel_decision":
        for e in _say("Cancelled. Nothing was recorded."):
            yield e
        return
    if kind == "suggested_prompt":
        question = str((action or {}).get("label") or question)

    intent = await analytics.decision_intent(question, history)
    if intent.intent != "question":
        async for e in _confirm_card(app, intent.intent, intent.reason, question):
            yield e
        return

    yield "message", {}
    async for item in analytics.answer(app, question, history):
        if isinstance(item, QnaToken):
            yield "token", {"delta": item.text}
        else:
            yield "why", {"citations": [c.model_dump() for c in item.citations], "rules": []}
