"""Application numbering, the submitted snapshot, the underwriter queue and the underwriter's decision
(approve, revert to the Relationship Manager, reject), each recorded in the application's history
(plain service, not an agent)."""
from __future__ import annotations

import secrets
import string
from datetime import datetime, timezone
from typing import Any

from pymongo import DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.db import APPLICATIONS, collection
from app.services.formatting import mask

STATUS_SUBMITTED = "Submitted to underwriter"
STATUS_APPROVED = "Approved"
STATUS_REVERTED = "Reverted to Relationship Manager"
STATUS_REJECTED = "Rejected"

# Underwriter decision -> (history event, status after it). Only a submitted application can be decided.
DECISIONS: dict[str, tuple[str, str]] = {
    "approve": ("Approved by underwriter", STATUS_APPROVED),
    "revert": ("Reverted to Relationship Manager", STATUS_REVERTED),
    "reject": ("Rejected by underwriter", STATUS_REJECTED),
}
REASON_REQUIRED = ("revert", "reject")


class DecisionError(ValueError):
    """The decision cannot be recorded (unknown decision, missing reason, or already decided)."""
ALPHABET = string.ascii_uppercase + string.digits


def new_number(today: datetime | None = None) -> str:
    """APP-YYYYMMDD-XXXXX (five random uppercase letters or digits)."""
    day = (today or datetime.now(timezone.utc)).strftime("%Y%m%d")
    return f"APP-{day}-{''.join(secrets.choice(ALPHABET) for _ in range(5))}"


EVENT_SUBMITTED = "Submitted"


def event(name: str, status: str, by: dict[str, Any] | None = None, note: str | None = None,
          at: datetime | None = None) -> dict[str, Any]:
    """One entry of an application's history: what happened, the status after it, who, when."""
    return {"at": at or datetime.now(timezone.utc), "event": name, "status": status,
            "by": {"username": by["username"], "name": by["name"], "role": by["role"]} if by else None, "note": note}


def submit(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Save the full snapshot with a number unique in `applications` (the number is the _id).
    The history starts with the submission; the submitter is filled in by set_submitter."""
    now = datetime.now(timezone.utc)
    for _ in range(20):
        number = new_number(now)
        doc = {"_id": number, "number": number, "status": STATUS_SUBMITTED, "submitted_at": now, **snapshot,
               "history": [event(EVENT_SUBMITTED, STATUS_SUBMITTED, at=now)]}
        try:
            collection(APPLICATIONS).insert_one(doc)
            return doc
        except DuplicateKeyError:
            continue
    raise RuntimeError("Could not allocate a unique application number.")


def get(number: str) -> dict[str, Any] | None:
    return collection(APPLICATIONS).find_one({"_id": number})


def set_submitter(number: str, user: dict[str, Any]) -> None:
    """Record which Relationship Manager submitted the application (also on its history entry)."""
    by = event(EVENT_SUBMITTED, STATUS_SUBMITTED, user)["by"]
    collection(APPLICATIONS).update_one(
        {"_id": number},
        {"$set": {"submitted_by": {"username": user["username"], "name": user["name"]}, "history.$[e].by": by}},
        array_filters=[{"e.event": EVENT_SUBMITTED, "e.by": None}])


EVENT_AUTHORITY = "Passed on underwriter's authority"


def save_guide_findings(number: str, record: dict[str, Any]) -> None:
    """Keep the analysis guide's findings with the application ({guide, items, basis, at}): they are worked out once
    per version of the application (see orchestrator/analytics.py) and listed with its open items."""
    collection(APPLICATIONS).update_one({"_id": number}, {"$set": {"guide_findings": record}})


def new_guide_waiver(item: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    """The underwriter's acceptance of one analysis-guide finding (an open item of kind "guide"), recorded when they
    approve on their authority."""
    return {"step_id": item["id"], "item": item["item"], "status_before": item["status"],
            "note": "Accepted when approving",
            "by": {"username": user["username"], "name": user["name"], "role": user["role"]},
            "at": datetime.now(timezone.utc)}


def new_verification(item: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    """The underwriter's verification of one value the applicant confirmed or corrected (an open item of kind
    "value" from services/review.py), recorded when they approve on their authority."""
    return {"key": item["id"], "item": item["item"], "value": item["value"], "note": "Verified when approving",
            "by": {"username": user["username"], "name": user["name"], "role": user["role"]},
            "at": datetime.now(timezone.utc)}


def decide(number: str, decision: str, reason: str, user: dict[str, Any], *,
           issues: list[dict[str, Any]] | None = None, waived: dict[str, Any] | None = None) -> dict[str, Any]:
    """Record an underwriter's decision: status, the decision with its reason, and a history entry, in one
    atomic update that only matches an application still awaiting review (so two decisions cannot race).

    issues: the open items when reverting (services/review.py), kept with the decision so the Relationship
            Manager's follow-up asks for exactly those.
    waived: when approving with open items, what the underwriter passed on their authority:
            {"allowances": [...], "verifications": [...], "guide_waivers": [...], "eligibility_result": {...}}
            (saved in the same update, with its own history entry before the approval)."""
    if decision not in DECISIONS:
        raise DecisionError("Unknown decision.")
    reason = reason.strip()
    if decision in REASON_REQUIRED and not reason:
        raise DecisionError("A reason is required to revert or reject an application.")
    name, status = DECISIONS[decision]
    entry = event(name, status, user, reason or None)
    sets: dict[str, Any] = {"status": status, "decision": {"decision": decision, "status": status, "reason": reason,
                                                           "by": entry["by"], "at": entry["at"],
                                                           "issues": issues or []}}
    history = [entry]
    pushes: dict[str, Any] = {}
    lists = ("allowances", "verifications", "guide_waivers")
    if waived and any(waived.get(k) for k in lists):
        passed = [a["rule_id"] + " " + a["text"] for a in waived.get("allowances") or []] + \
                 [x["item"] for x in waived.get("verifications") or []] + \
                 [g["item"] for g in waived.get("guide_waivers") or []]
        history = [event(EVENT_AUTHORITY, STATUS_SUBMITTED, user, "; ".join(passed), at=entry["at"]), entry]
        if waived.get("eligibility_result"):
            sets["eligibility_result"] = waived["eligibility_result"]
        pushes = {k: {"$each": waived.get(k) or []} for k in lists}
    doc = collection(APPLICATIONS).find_one_and_update(
        {"_id": number, "status": STATUS_SUBMITTED},
        {"$set": sets, "$push": {"history": {"$each": history}, **pushes}},
        return_document=ReturnDocument.AFTER)
    if doc is None:
        current = collection(APPLICATIONS).find_one({"_id": number}, {"status": 1})
        if current is None:
            raise LookupError(number)
        raise DecisionError(f"This application is already {current.get('status', 'decided').lower()}; "
                            "it can no longer be decided.")
    return doc


# ---------- revert follow-up and resubmission ----------
# Each revert decision gets one record in `reverts` (oldest first): the underwriter's remark, what the
# Relationship Manager was asked for, their answers and files, the conversation, and the eligibility before
# and after. Only the latest record can be open, and only while the application is reverted.
REVERT_OPEN = "open"
REVERT_RESUBMITTED = "resubmitted"
EVENT_RESUBMITTED = "Resubmitted by Relationship Manager"


def used_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The files of a revert that answered a request: a requested document (request_ids) or a requested value
    read from it (values). Files that matched nothing stay on the record for audit, but are not changes."""
    return [d for d in documents if d.get("request_ids") or d.get("values")]


def current_revert(app: dict[str, Any]) -> dict[str, Any] | None:
    """The open revert record of a reverted application (None if not reverted or not started yet)."""
    if app.get("status") != STATUS_REVERTED:
        return None
    reverts = app.get("reverts") or []
    return reverts[-1] if reverts and reverts[-1].get("status") == REVERT_OPEN else None


def start_revert(number: str, record: dict[str, Any]) -> dict[str, Any] | None:
    """Add the record for the current revert, once: a second start (another tab) changes nothing.
    Returns the application after it (None if it does not exist)."""
    collection(APPLICATIONS).update_one(
        {"_id": number, "status": STATUS_REVERTED, "reverts.n": {"$ne": record["n"]}},
        {"$push": {"reverts": record}})
    return get(number)


def save_revert(number: str, n: int, fields: dict[str, Any], messages: list[dict[str, Any]]) -> None:
    """Append to revert n's conversation (also after its resubmission, for the closing message), and update
    its answers while it is still open."""
    col = collection(APPLICATIONS)
    if fields:
        col.update_one({"_id": number, "status": STATUS_REVERTED},
                       {"$set": {f"reverts.$[r].{k}": v for k, v in fields.items()}},
                       array_filters=[{"r.n": n, "r.status": REVERT_OPEN}])
    if messages:
        col.update_one({"_id": number}, {"$push": {"reverts.$[r].messages": {"$each": messages}}},
                       array_filters=[{"r.n": n}])


EVENT_ALLOWED = "Check allowed by underwriter"


def new_allowance(row: dict[str, Any], note: str, user: dict[str, Any]) -> dict[str, Any]:
    """The underwriter's allowance for one check (an Unknown or Refer row of the eligibility result)."""
    return {"rule_id": row["rule_id"], "text": row["text"], "status_before": row["status"],
            "needs": list(row.get("inputs_needed") or row.get("inputs_missing") or []), "note": note.strip()[:1000],
            "by": {"username": user["username"], "name": user["name"], "role": user["role"]},
            "at": datetime.now(timezone.utc)}


def allow_check(number: str, allowance: dict[str, Any], eligibility_result: dict[str, Any],
                user: dict[str, Any]) -> dict[str, Any]:
    """Record that the underwriter lets a check pass without the value it lacks: the allowance (kept in
    `allowances`, re-applied whenever eligibility is re-checked), the eligibility result with the check
    marked, and a history entry. Field values are not changed. Only while the application awaits review.
    `allowance` comes from new_allowance (so the marked result and the record carry the same who and when)."""
    entry = event(EVENT_ALLOWED, STATUS_SUBMITTED, user,
                  f"{allowance['rule_id']} {allowance['text']}" + (f": {allowance['note']}" if allowance.get("note")
                                                                    else ""), at=allowance["at"])
    doc = collection(APPLICATIONS).find_one_and_update(
        {"_id": number, "status": STATUS_SUBMITTED, "allowances.rule_id": {"$ne": allowance["rule_id"]}},
        {"$set": {"eligibility_result": eligibility_result}, "$push": {"allowances": allowance, "history": entry}},
        return_document=ReturnDocument.AFTER)
    if doc is None:
        current = collection(APPLICATIONS).find_one({"_id": number}, {"status": 1, "allowances": 1})
        if current is None:
            raise LookupError(number)
        if any(a.get("rule_id") == allowance["rule_id"] for a in current.get("allowances") or []):
            raise DecisionError(f"{allowance['rule_id']} is already allowed.")
        raise DecisionError(f"This application is {current.get('status', 'decided').lower()}; checks can only be "
                            "allowed while it awaits review.")
    return doc


def resubmit(number: str, n: int, updates: dict[str, Any], revert_fields: dict[str, Any], note: str,
             user: dict[str, Any]) -> dict[str, Any]:
    """Resubmit a reverted application with the new details, in one atomic update that only matches it while
    it is still reverted with revert n open: status back to awaiting review, the revert's decision cleared
    (it stays in the history and in the revert record), the record closed, a history entry added."""
    entry = event(EVENT_RESUBMITTED, STATUS_SUBMITTED, user, note or None)
    sets = {"status": STATUS_SUBMITTED, "decision": None, "resubmitted_at": entry["at"], **updates,
            **{f"reverts.$[r].{k}": v for k, v in revert_fields.items()},
            "reverts.$[r].status": REVERT_RESUBMITTED, "reverts.$[r].resubmitted_at": entry["at"],
            "reverts.$[r].resubmitted_by": entry["by"]}
    doc = collection(APPLICATIONS).find_one_and_update(
        {"_id": number, "status": STATUS_REVERTED, "reverts": {"$elemMatch": {"n": n, "status": REVERT_OPEN}}},
        {"$set": sets, "$push": {"history": entry}}, array_filters=[{"r.n": n}],
        return_document=ReturnDocument.AFTER)
    if doc is None:
        raise DecisionError("This application is no longer reverted, so it can't be resubmitted.")
    return doc


LOAN_AMOUNT_KEY = "proposed_loan_inr"
TENURE_KEY = "requested_tenure_months"


def _detail(doc: dict[str, Any], key: str) -> dict[str, Any] | None:
    return next((d for d in doc.get("details") or [] if d.get("key") == key), None)


REFERRED = "Refer to underwriter"
DECIDED_STATUSES = frozenset({STATUS_APPROVED, STATUS_REVERTED, STATUS_REJECTED})


def shown_outcome(outcome: str | None, status: str | None) -> str | None:
    """The eligibility outcome to show next to the status. Once the underwriter has decided (approved,
    reverted or rejected), the application is no longer "referred to underwriter"; the status says what
    happened. Only an application still awaiting review is shown as referred."""
    return None if outcome == REFERRED and status in DECIDED_STATUSES else outcome


def _row(d: dict[str, Any]) -> dict[str, Any]:
    amount, tenure = _detail(d, LOAN_AMOUNT_KEY), _detail(d, TENURE_KEY)
    return {"number": d["number"], "status": d.get("status"), "submitted_at": d.get("submitted_at"),
            "product": (d.get("product") or {}).get("name"), "category": d.get("category"),
            "applicant_name": d.get("applicant_name"),
            "outcome": shown_outcome((d.get("eligibility_result") or {}).get("outcome"), d.get("status")),
            "loan_amount": amount.get("value") if amount else None,
            "loan_amount_display": amount.get("display") if amount else None,
            "tenure_months": tenure.get("value") if tenure else None,
            "decision_reason": mask((d.get("decision") or {}).get("reason") or "") or None}


ROW_FIELDS = {"number": 1, "status": 1, "submitted_at": 1, "product.name": 1, "category": 1, "applicant_name": 1,
              "eligibility_result.outcome": 1, "details": 1, "decision.reason": 1}


def submitted_by(username: str, limit: int = 500) -> list[dict[str, Any]]:
    """Applications this Relationship Manager submitted, newest first."""
    docs = collection(APPLICATIONS).find({"submitted_by.username": username}, ROW_FIELDS) \
        .sort("submitted_at", DESCENDING).limit(limit)
    return [_row(d) for d in docs]


def dashboard(username: str, recent: int = 5) -> dict[str, Any]:
    """Counts and the latest applications for one Relationship Manager. Every application is in exactly one of
    submitted (awaiting the underwriter, split into eligible and referred), approved, reverted or rejected."""
    rows = submitted_by(username)
    awaiting = [r for r in rows if r["status"] == STATUS_SUBMITTED]
    counts = {
        "submitted": len(awaiting),
        "eligible": sum(1 for r in awaiting if r["outcome"] == "Eligible"),
        "referred": sum(1 for r in awaiting if r["outcome"] == REFERRED),
        "approved": sum(1 for r in rows if r["status"] == STATUS_APPROVED),
        "reverted": sum(1 for r in rows if r["status"] == STATUS_REVERTED),
        "rejected": sum(1 for r in rows if r["status"] == STATUS_REJECTED),
    }
    return {"counts": counts, "recent": rows[:recent]}


def queue(limit: int = 200) -> list[dict[str, Any]]:
    """Every application, newest first: those awaiting review and those already decided."""
    docs = collection(APPLICATIONS).find({}, {**ROW_FIELDS, "submitted_by": 1}) \
        .sort("submitted_at", DESCENDING).limit(limit)
    return [{**_row(d), "submitted_by": (d.get("submitted_by") or {}).get("name")} for d in docs]
