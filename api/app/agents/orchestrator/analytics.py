"""Entry point for the underwriter analytics chat (only the orchestrator imports agents).

The QnA agent answers questions about one submitted application from its saved data and the policy; this
module turns that into the same events the assistant chat streams. It also handles approve / revert /
reject asked for in the chat: the request is never recorded straight from the text. The chat replies with a
confirmation card (decision, editable reason, Confirm / Cancel), and only the Confirm action records the
decision, through the same service, status and history entry as the decision buttons.

An instruction to fill in a missing value or let an open check (Unknown or Refer) pass works the same way:
an allowance card, then Confirm. The value is never written into the application; the check passes with an
"allowed by underwriter" marker (who, when, their words), the outcome is summarised again, and the history
gets an entry. Allowances are re-applied whenever eligibility is re-checked later.

Approve and revert work from the open items (services/review.py), like a real underwriter's checklist:
- Approve: every open item must be one the policy lets the underwriter pass on their own authority. If so,
  the card lists what is being passed and Confirm records those passes and the approval together. If not,
  the chat says which items can't be waived and why, and offers a revert with the list of issues instead.
- Revert: the remark is generated from the open items, one line per item saying what the RM must provide or
  correct; the items are saved with the decision so the RM's follow-up asks for exactly those.
The decision buttons on the report page go through the same record_decision().
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any

from app import llm
from app.agents.eligibility import agent as eligibility
from app.agents.qna import analytics
from app.agents.qna.schemas import QnaToken
from app.services import application, review

log = logging.getLogger(__name__)
Event = tuple[str, dict[str, Any]]

LABEL = {"approve": "Approve", "revert": "Revert to RM", "reject": "Reject"}
DONE = {"approve": "approved", "revert": "reverted to the Relationship Manager", "reject": "rejected"}


async def draft_decision_reason(app: dict[str, Any], decision: str, note: str = "") -> str:
    """The reason to show for the underwriter to edit. Approve and revert are generated in code from the open
    items (what is passed on their authority / what the RM must do); reject, and a revert with nothing open,
    are drafted by the AI from the application and the policy."""
    if decision == "approve":
        return review.approval_note(app, note)
    if decision == "revert" and (text := review.revert_note(app, note)):
        return text
    return await analytics.draft_decision_reason(app, decision, note)


def blocked_message(blocking: list[dict[str, Any]]) -> str:
    """Why the application can't be approved on the underwriter's authority (shown in the chat and the dialog)."""
    lines = [f"- **{i['item']}** ({i['status']}): {i['reason']} {i['waiver']}." for i in blocking]
    return ("I can't approve this on your authority. The policy doesn't let these be waived:\n"
            + "\n".join(lines) + "\n\nThe application needs to go back to the Relationship Manager for them.")


# ---------- the analysis guide's findings ----------
# The guide's own steps (bank statement conduct, red flags, ...) are assessed by the model once per version of
# the application and saved with it, so the open items, approve and revert all see the same findings. A new
# version (a resubmission after a revert) is assessed again.
def _basis(app: dict[str, Any]) -> str:
    """Which version of the application the findings were worked out for."""
    return f"{app.get('resubmitted_at') or app.get('submitted_at')}|{len(app.get('reverts') or [])}"


def needs_guide_review(app: dict[str, Any]) -> bool:
    return (app.get("guide_findings") or {}).get("basis") != _basis(app)


async def with_guide_review(app: dict[str, Any]) -> dict[str, Any]:
    """The application with the analysis guide's findings for its current version (worked out and saved when
    missing). If the model fails, the application is returned without them; they are tried again next time."""
    if not needs_guide_review(app):
        return app
    try:
        found = await analytics.guide_findings(app)
    except llm.LLMError:
        log.exception("Analysis guide review failed for %s", app.get("number"))
        return app
    record = {**(found or {"guide": None, "items": []}), "basis": _basis(app), "at": datetime.now(timezone.utc)}
    await asyncio.to_thread(application.save_guide_findings, app["number"], record)
    return {**app, "guide_findings": record}


def _guide_status(app: dict[str, Any]) -> tuple[Event, Event] | None:
    """Status lines for a guide review about to run (it takes a few seconds), or None when it is saved already."""
    if not needs_guide_review(app):
        return None
    status_id = f"guide-{app['number']}-{uuid.uuid4().hex[:8]}"
    return (("block", {"block": {"type": "status", "id": status_id, "state": "busy",
                                 "label": "Reviewing the application against the analysis guide"}}),
            ("block", {"block": {"type": "status", "id": status_id, "state": "done",
                                 "label": "Analysis guide reviewed"}}))


async def record_decision(app: dict[str, Any], decision: str, reason: str, user: dict[str, Any]) -> dict[str, Any]:
    """Record approve / revert / reject (the chat's Confirm and the decision buttons both come here).
    Approve re-checks the open items now (never trusting an older card): any item the policy doesn't let the
    underwriter waive stops it; the others are passed on their authority in the same update as the approval.
    Raises application.DecisionError with the reason when it can't be recorded."""
    if decision in ("approve", "revert"):
        app = await with_guide_review(app)  # the guide's findings count as open items too
    if decision == "approve":
        check = review.approval(app)
        if check["blocking"]:
            raise application.DecisionError(blocked_message(check["blocking"]).replace("**", ""))
        waived = None
        if check["waive"]:
            rows = {r["rule_id"]: r for r in (app.get("eligibility_result") or {}).get("results", [])}
            allowances = [application.new_allowance(rows[i["id"]], "Passed on my authority when approving", user)
                          for i in check["waive"] if i["kind"] == "check" and i["id"] in rows]
            verifications = [application.new_verification(i, user) for i in check["waive"] if i["kind"] == "value"]
            guide_waivers = [application.new_guide_waiver(i, user) for i in check["waive"] if i["kind"] == "guide"]
            result = app.get("eligibility_result")
            if allowances:  # the checks pass with the "allowed by underwriter" marker; the outcome is summarised again
                result = eligibility.allow(result, [*(app.get("allowances") or []), *allowances])
                result["explanation"] = await eligibility.explain(result)
            waived = {"allowances": allowances, "verifications": verifications, "guide_waivers": guide_waivers,
                      "eligibility_result": result}
        reason = reason or review.approval_note(app)
        return await asyncio.to_thread(application.decide, app["number"], decision, reason, user, waived=waived)
    issues = review.public(review.open_items(app)) if decision == "revert" else None
    return await asyncio.to_thread(application.decide, app["number"], decision, reason, user, issues=issues)


def _say(text: str) -> list[Event]:
    return [("message", {}), ("token", {"delta": text})]


def _items_block(items: list[dict[str, Any]], title: str, column: str) -> Event:
    """A table of open items for a card: what each is, why it's open, and `column` (what is done with it)."""
    key = "reason" if column == "Why it's open" else "todo"
    return "block", {"block": {"type": "table", "title": title, "columns": ["Item", "Status", column],
                               "status_column": 1,
                               "rows": [[i["item"], i["status"], i[key]] for i in items]}}


async def _confirm_card(app: dict[str, Any], decision: str, reason: str, message: str) -> AsyncIterator[Event]:
    """Ask the underwriter to confirm: the stated reason, or a generated / AI-drafted one when none was given.
    Approve first checks the open items, as an underwriter would before signing off."""
    if app.get("status") != application.STATUS_SUBMITTED:
        for e in _say(f"This application is already **{app.get('status', 'decided').lower()}**, so it can't be "
                      f"decided again. Its history has the earlier decision."):
            yield e
        return
    items: list[dict[str, Any]] = []
    if decision in ("approve", "revert"):  # the analysis guide's findings are open items too
        status = _guide_status(app)
        if status:
            yield "message", {}
            yield status[0]
        app = await with_guide_review(app)
        if status:
            yield status[1]
    if decision == "approve":
        check = review.approval(app)
        if check["blocking"]:
            # Not waivable: say why, then offer the revert with every open item as the remark.
            for e in _say(blocked_message(check["blocking"])):
                yield e
            decision, reason = "revert", ""
        items = check["waive"]
    if decision == "revert":
        items = review.open_items(app)
    yield "message", {}
    if decision == "approve" or (decision == "revert" and items):
        # Generated in code from the open items; the underwriter's own words (if they gave any) go first.
        drafted = True
        reason = await draft_decision_reason(app, decision, reason)
    else:
        drafted = not reason
        if drafted:
            status_id = f"draft-{app['number']}-{decision}"
            yield "block", {"block": {"type": "status", "id": status_id, "state": "busy",
                                      "label": "Drafting a reason from the application and the policy"}}
            reason = await draft_decision_reason(app, decision, message)
            yield "block", {"block": {"type": "status", "id": status_id, "state": "done", "label": "Reason drafted"}}
    if decision == "approve":
        intro = (f"Please confirm: **Approve** application {app['number']}. "
                 + (f"{len(items)} open item{'s' if len(items) != 1 else ''} will be passed on your authority "
                    "(each is one the policy lets you waive), with your name in the history. " if items
                    else "Every policy check passes. ")
                 + "Nothing is recorded until you confirm.")
    else:
        intro = (f"Please confirm: **{LABEL[decision]}** application {app['number']}. "
                 + ("The remark below lists what the Relationship Manager must provide or correct; edit it if "
                    "needed. " if decision == "revert" and items else
                    "I drafted the reason below from the application and the policy; check and edit it. " if drafted
                    else "Your reason is below; you can edit it. ")
                 + "The Relationship Manager will see it. Nothing is recorded until you confirm.")
    yield "token", {"delta": intro}
    if items:
        yield _items_block(items, "Passed on your authority" if decision == "approve" else "Issues for the RM",
                           "Why it's open" if decision == "approve" else "What the RM must do")
    yield "block", {"block": {"type": "decision", "decision": decision, "label": LABEL[decision], "reason": reason,
                              "drafted": drafted, "reason_required": decision in application.REASON_REQUIRED,
                              # generated in code from the open items (approve, revert), not by the AI
                              "generated": decision == "approve" or (decision == "revert" and bool(items))}}


async def _record(app: dict[str, Any], action: dict[str, Any], user: dict[str, Any]) -> AsyncIterator[Event]:
    decision = str(action.get("decision") or "")
    reason = str(action.get("reason") or "")[:2000]
    try:
        doc = await record_decision(app, decision, reason, user)
    except application.DecisionError as e:
        for ev in _say(f"Nothing was recorded. {e}"):
            yield ev
        return
    log.info("%s: %s by %s (analytics chat)", app["number"], decision, user["username"])
    passed = len(doc.get("allowances") or []) - len(app.get("allowances") or []) + \
        len(doc.get("verifications") or []) - len(app.get("verifications") or [])
    for ev in _say(f"Done. Application {app['number']} is **{DONE.get(decision, doc['status'])}**, and the decision "
                   "is in its history"
                   + (f", with {passed} item{'s' if passed != 1 else ''} passed on your authority." if passed > 0
                      else " with your reason; the Relationship Manager can see both." if decision != "approve"
                      else ".")):
        yield ev
    yield "decided", {"status": doc["status"], "decision": decision}


def _allow_card(app: dict[str, Any], rule_id: str, note: str) -> list[Event]:
    """Ask the underwriter to confirm letting a check pass. The field value is not written."""
    if app.get("status") != application.STATUS_SUBMITTED:
        return _say(f"This application is **{app.get('status', 'decided').lower()}**, so its checks can't be "
                    "changed now.")
    check = next((c for c in analytics.open_checks(app) if c["rule_id"] == rule_id), None)
    if check is None:
        return _say(f"{rule_id} isn't open (Unknown or Refer), so there is nothing to allow.")
    row = next(r for r in app["eligibility_result"]["results"] if r["rule_id"] == rule_id)
    ok, why = review.waiver(row)
    if not ok:  # the policy doesn't let the underwriter pass it: the value has to come from the RM
        return _say(f"I can't let **{check['rule_id']} {check['text']}** pass on your authority. {why}. "
                    "Revert the application to the Relationship Manager to get it, for example *revert it to the RM*.")
    missing = f" The missing value ({', '.join(check['needs'])}) stays empty in the application." if check["needs"] \
        else ""
    return [*_say(f"Please confirm: let **{check['rule_id']} {check['text']}** ({check['status']}) pass, marked as "
                  f"allowed by you.{missing} Your note is kept with the marker. Nothing changes until you confirm."),
            ("block", {"block": {"type": "allowance", "rule_id": check["rule_id"], "text": check["text"],
                                 "status": check["status"], "needs": check["needs"], "note": note}})]


async def _record_allow(app: dict[str, Any], action: dict[str, Any], user: dict[str, Any]) -> AsyncIterator[Event]:
    rule_id = str(action.get("rule_id") or "")
    note = str(action.get("note") or "")[:1000]
    rows = (app.get("eligibility_result") or {}).get("results", [])
    row = next((r for r in rows if r["rule_id"] == rule_id and r["status"] in ("Unknown", "Refer")), None)
    if row is None or app.get("status") != application.STATUS_SUBMITTED:
        for e in _say("Nothing was changed: that check is no longer open on an application awaiting review."):
            yield e
        return
    if not review.waiver(row)[0]:  # checked again at Confirm, in case the card is old
        for e in _say(f"Nothing was changed: {review.waiver(row)[1]}."):
            yield e
        return
    allowance = application.new_allowance(row, note, user)
    result = eligibility.allow(app["eligibility_result"], [*(app.get("allowances") or []), allowance])
    # Always rewritten: even when the outcome stays the same, the old text still describes the allowed check
    # as open, and the revert remark and the RM's requests are drafted from it.
    result["explanation"] = await eligibility.explain(result)
    try:
        doc = await asyncio.to_thread(application.allow_check, app["number"], allowance, result, user)
    except application.DecisionError as e:
        for ev in _say(f"Nothing was changed: {e}"):
            yield ev
        return
    log.info("%s: %s allowed by %s", app["number"], rule_id, user["username"])
    outcome = (doc.get("eligibility_result") or {}).get("outcome")
    for ev in _say(f"Done. **{rule_id} {row['text']}** now passes, marked as allowed by you"
                   + (" (the missing value stays empty)" if allowance["needs"] else "")
                   + f". It's in the application's history. Eligibility outcome: **{outcome}**."):
        yield ev
    yield "decided", {"status": doc["status"], "decision": None}


def _open_items(app: dict[str, Any]) -> list[Event]:
    """A general "what is the issue / missing / to be checked" question: the open items (status Unknown or Refer,
    and the analysis guide's findings; services/review.py), each with a short reason and whether the underwriter may pass it on
    their authority. Checks that pass, including allowed ones, and verified values are left out."""
    items = review.open_items(app)
    if not items:
        allowed = " Checks you allowed count as passed." if app.get("allowances") else ""
        return _say(f"Nothing to check: no check or value is Unknown or Refer.{allowed} You can approve it, or "
                    "ask about a particular check or field for its detail.")
    checks = [i for i in items if i["kind"] == "check"]
    values = [i for i in items if i["kind"] == "value"]
    guide = [i for i in items if i["kind"] == "guide"]
    parts = ([f"{len(checks)} check{'s' if len(checks) != 1 else ''}"] if checks else []) + \
        ([f"{len(values)} value{'s' if len(values) != 1 else ''} the applicant confirmed or corrected"] if values else []) + \
        ([f"{len(guide)} analysis-guide finding{'s' if len(guide) != 1 else ''}"] if guide else [])
    blocking = [i for i in items if not i["waivable"]]
    # What the underwriter can do next, in the terms the policy gives them.
    if blocking:
        nxt = (f"{len(blocking)} of them can't be waived under the policy ("
               + ", ".join(i["item"].split(" ", 1)[0] for i in blocking)
               + "), so the application can't be approved as it stands: revert it to the RM to get them.")
    else:
        nxt = ("All of them can be passed on your authority: say *approve it* to approve with them passed, or "
               "*revert it to the RM* to ask for them.")
    text = (f"**{len(items)} item{'s' if len(items) != 1 else ''} to resolve** ({', '.join(parts)}). "
            f"Nothing else is open. {nxt}")
    cites = [{"source": c.get("source"), "section": c.get("section"), "page": c.get("page"),
              "chunk_id": c.get("chunk_id")} for i in checks if (c := i["citation"]) and c.get("source")]
    return [*_say(text),
            ("block", {"block": {"type": "table", "columns": ["Item", "Status", "Why it's open", "Can you pass it?"],
                                 "status_column": 1,
                                 "rows": [[i["item"], i["status"], i["reason"], i["waiver"]] for i in items]}}),
            *([("why", {"citations": cites, "rules": [i["id"] for i in checks]})] if checks else [])]


async def run(app: dict[str, Any], question: str, history: list[dict], user: dict[str, Any],
              action: dict[str, Any] | None = None, pending: dict[str, Any] | None = None) -> AsyncIterator[Event]:
    """(event, data) pairs: message, token..., block, why, decided. `pending` is the confirmation card awaiting
    an answer; a typed reply the LLM reads as a clear yes confirms it, a no cancels it."""
    if pending and question and not action:
        answer = await analytics.confirmation_intent(question, pending)
        if answer == "confirm":
            action = ({"type": "confirm_allow", "rule_id": pending.get("rule_id"), "note": pending.get("note")}
                      if pending.get("type") == "allowance" else
                      {"type": "confirm_decision", "decision": pending.get("decision"), "reason": pending.get("reason")})
        elif answer == "cancel":
            action = {"type": "cancel_allow" if pending.get("type") == "allowance" else "cancel_decision"}
    kind = (action or {}).get("type")
    if kind == "confirm_decision":
        async for e in _record(app, action or {}, user):
            yield e
        return
    if kind == "confirm_allow":
        async for e in _record_allow(app, action or {}, user):
            yield e
        return
    if kind in ("cancel_decision", "cancel_allow"):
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
    allow = await analytics.allow_intent(app, question, history)
    if allow.allow and allow.rule_id:
        for e in _allow_card(app, allow.rule_id, allow.note):
            yield e
        return
    if await analytics.open_items_intent(question, history):
        status = _guide_status(app)  # the guide's findings are worked out once, the first time they are needed
        if status:
            yield "message", {}
            yield status[0]
        app = await with_guide_review(app)
        if status:
            yield status[1]
        for e in _open_items(app):
            yield e
        return

    yield "message", {}
    async for item in analytics.answer(app, question, history):
        if isinstance(item, QnaToken):
            yield "token", {"delta": item.text}
        else:
            yield "why", {"citations": [c.model_dump() for c in item.citations], "rules": []}
