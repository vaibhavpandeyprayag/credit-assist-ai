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


def decide(number: str, decision: str, reason: str, user: dict[str, Any]) -> dict[str, Any]:
    """Record an underwriter's decision: status, the decision with its reason, and a history entry, in one
    atomic update that only matches an application still awaiting review (so two decisions cannot race)."""
    if decision not in DECISIONS:
        raise DecisionError("Unknown decision.")
    reason = reason.strip()
    if decision in REASON_REQUIRED and not reason:
        raise DecisionError("A reason is required to revert or reject an application.")
    name, status = DECISIONS[decision]
    entry = event(name, status, user, reason or None)
    doc = collection(APPLICATIONS).find_one_and_update(
        {"_id": number, "status": STATUS_SUBMITTED},
        {"$set": {"status": status, "decision": {"decision": decision, "status": status, "reason": reason,
                                                  "by": entry["by"], "at": entry["at"]}},
         "$push": {"history": entry}},
        return_document=ReturnDocument.AFTER)
    if doc is None:
        current = collection(APPLICATIONS).find_one({"_id": number}, {"status": 1})
        if current is None:
            raise LookupError(number)
        raise DecisionError(f"This application is already {current.get('status', 'decided').lower()}; "
                            "it can no longer be decided.")
    return doc


LOAN_AMOUNT_KEY = "proposed_loan_inr"
TENURE_KEY = "requested_tenure_months"


def _detail(doc: dict[str, Any], key: str) -> dict[str, Any] | None:
    return next((d for d in doc.get("details") or [] if d.get("key") == key), None)


def _row(d: dict[str, Any]) -> dict[str, Any]:
    amount, tenure = _detail(d, LOAN_AMOUNT_KEY), _detail(d, TENURE_KEY)
    return {"number": d["number"], "status": d.get("status"), "submitted_at": d.get("submitted_at"),
            "product": (d.get("product") or {}).get("name"), "category": d.get("category"),
            "applicant_name": d.get("applicant_name"),
            "outcome": (d.get("eligibility_result") or {}).get("outcome"),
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
    """Counts and the latest applications for one Relationship Manager."""
    rows = submitted_by(username)
    month_start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    counts = {
        "submitted": len(rows),
        "this_month": sum(1 for r in rows if r["submitted_at"] and r["submitted_at"] >= month_start),
        "eligible": sum(1 for r in rows if r["outcome"] == "Eligible"),
        "referred": sum(1 for r in rows if r["outcome"] == "Refer to underwriter"),
        "total_amount": sum(r["loan_amount"] for r in rows if isinstance(r["loan_amount"], (int, float))),
        "reverted": sum(1 for r in rows if r["status"] == STATUS_REVERTED),
        "rejected": sum(1 for r in rows if r["status"] == STATUS_REJECTED),
        "approved": sum(1 for r in rows if r["status"] == STATUS_APPROVED),
    }
    return {"counts": counts, "recent": rows[:recent]}


def queue(limit: int = 200) -> list[dict[str, Any]]:
    """Every application, newest first: those awaiting review and those already decided."""
    docs = collection(APPLICATIONS).find({}, {**ROW_FIELDS, "submitted_by": 1}) \
        .sort("submitted_at", DESCENDING).limit(limit)
    return [{**_row(d), "submitted_by": (d.get("submitted_by") or {}).get("name")} for d in docs]
