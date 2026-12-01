"""The underwriter's decision on a submitted application (Underwriters only).

    POST /api/applications/{number}/decision        {decision: approve | revert | reject, reason}
         records the decision, its reason and a history entry; returns the updated report view.
         A reason is required to revert or reject. 409 when the application is no longer awaiting review.
    POST /api/applications/{number}/decision/draft  {decision, note?} -> {reason, items, blocking}
         the reason to show, nothing recorded: for approve, the items passed on the underwriter's authority (or,
         in `blocking`, the items the policy does not let them waive); for revert, one line per open item saying
         what the RM must do; for reject, an AI draft from the application data and the policy.

Approve re-checks the open items when it is recorded: an item that can't be waived refuses it (422, with why);
the others are passed on the underwriter's authority in the same update (orchestrator/analytics.py).

A reverted or rejected application shows its status and reason to the Relationship Manager who submitted it
(their application list, the report and its history).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.agents.orchestrator import analytics
from app.api.auth import require_role
from app.api.report import visible_application
from app.services import application, report_pdf, review

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["decision"])

Decision = Literal["approve", "revert", "reject"]


class DecisionRequest(BaseModel):
    decision: Decision
    reason: str = Field(default="", max_length=2000)


class DraftRequest(BaseModel):
    decision: Decision
    note: str = Field(default="", max_length=1000)


@router.post("/applications/{number}/decision")
async def decide(number: str, body: DecisionRequest,
                 user: dict[str, Any] = Depends(require_role("uw"))) -> dict[str, Any]:
    app = await visible_application(number, user)
    try:
        doc = await analytics.record_decision(app, body.decision, body.reason, user)
    except application.DecisionError as e:
        raise HTTPException(409 if "already" in str(e) else 422, str(e)) from None
    except LookupError:
        raise HTTPException(404, "Application not found.") from None
    log.info("%s: %s by %s", number, body.decision, user["username"])
    return report_pdf.view(doc)


@router.post("/applications/{number}/decision/draft")
async def draft(number: str, body: DraftRequest, user: dict[str, Any] = Depends(require_role("uw"))) -> dict[str, Any]:
    app = await visible_application(number, user)
    if body.decision in ("approve", "revert"):
        app = await analytics.with_guide_review(app)  # the analysis guide's findings are open items too
    # The open items behind the reason: passed on authority (approve) or asked from the RM (revert).
    check = review.approval(app)
    items = check["waive"] if body.decision == "approve" else review.open_items(app) if body.decision == "revert" else []
    blocking = check["blocking"] if body.decision == "approve" else []
    reason = "" if blocking else await analytics.draft_decision_reason(app, body.decision, body.note)
    return {"reason": reason, "items": review.public(items), "blocking": review.public(blocking),
            "blocked_message": analytics.blocked_message(blocking).replace("**", "") if blocking else ""}
