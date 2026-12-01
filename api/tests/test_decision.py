"""The underwriter's decision: status, reason and history are recorded together, only once."""
from typing import Any

import pytest

from app.services import application, report_pdf

UW = {"username": "uw1", "name": "Uma Underwriter", "role": "uw"}


class FakeCollection:
    """Just enough of a pymongo collection for application.decide."""

    def __init__(self, docs: list[dict[str, Any]]):
        self.docs = {d["_id"]: d for d in docs}

    def _match(self, doc: dict[str, Any], flt: dict[str, Any]) -> bool:
        return all(doc.get(k) == v for k, v in flt.items())

    def find_one(self, flt: dict[str, Any], _projection: Any = None) -> dict[str, Any] | None:
        return next((d for d in self.docs.values() if self._match(d, flt)), None)

    def find_one_and_update(self, flt, update, return_document=None):
        doc = self.find_one(flt)
        if doc is None:
            return None
        doc.update(update["$set"])
        for k, v in update["$push"].items():
            # {"$each": [...]} pushes several values, as in MongoDB
            doc.setdefault(k, []).extend(v["$each"] if isinstance(v, dict) and "$each" in v else [v])
        return doc


@pytest.fixture
def col(monkeypatch):
    fake = FakeCollection([{"_id": "APP-20261120-AAAAA", "number": "APP-20261120-AAAAA",
                            "status": application.STATUS_SUBMITTED,
                            "history": [application.event("Submitted", application.STATUS_SUBMITTED)]}])
    monkeypatch.setattr(application, "collection", lambda _name: fake)
    return fake


@pytest.mark.parametrize("decision,status", [("approve", application.STATUS_APPROVED),
                                             ("revert", application.STATUS_REVERTED),
                                             ("reject", application.STATUS_REJECTED)])
def test_decision_sets_status_reason_and_history(col, decision, status):
    doc = application.decide("APP-20261120-AAAAA", decision, "  Salary slips for Sep 2025 are missing.  ", UW)
    assert doc["status"] == status
    assert doc["decision"]["reason"] == "Salary slips for Sep 2025 are missing."
    last = doc["history"][-1]
    assert last["status"] == status and last["note"] == "Salary slips for Sep 2025 are missing."
    assert last["by"] == {"username": "uw1", "name": "Uma Underwriter", "role": "uw"}
    assert len(doc["history"]) == 2


@pytest.mark.parametrize("decision", ["revert", "reject"])
def test_revert_and_reject_need_a_reason(col, decision):
    with pytest.raises(application.DecisionError, match="reason is required"):
        application.decide("APP-20261120-AAAAA", decision, "   ", UW)
    assert col.docs["APP-20261120-AAAAA"]["status"] == application.STATUS_SUBMITTED


def test_approve_without_reason_records_no_note(col):
    doc = application.decide("APP-20261120-AAAAA", "approve", "", UW)
    assert doc["history"][-1]["note"] is None


def test_an_application_is_decided_only_once(col):
    application.decide("APP-20261120-AAAAA", "reject", "HL-ELG-12 failed.", UW)
    with pytest.raises(application.DecisionError, match="already rejected"):
        application.decide("APP-20261120-AAAAA", "approve", "", UW)
    assert col.docs["APP-20261120-AAAAA"]["status"] == application.STATUS_REJECTED


def test_unknown_application_and_decision(col):
    with pytest.raises(LookupError):
        application.decide("APP-20261120-ZZZZZ", "approve", "", UW)
    with pytest.raises(application.DecisionError, match="Unknown"):
        application.decide("APP-20261120-AAAAA", "escalate", "x", UW)


def test_report_view_shows_the_decision_masked():
    doc = {"number": "APP-20261120-AAAAA", "status": application.STATUS_REVERTED,
           "decision": {"decision": "revert", "status": application.STATUS_REVERTED,
                        "reason": "PAN ABCDE1234F does not match the bureau.", "by": UW, "at": None}}
    d = report_pdf.view(doc)["decision"]
    assert d["label"] == "Reverted to Relationship Manager" and d["by"] == "Uma Underwriter"
    assert "ABCDE1234F" not in d["reason"] and "ABCDE****F" in d["reason"]
    assert report_pdf.view({"number": "APP-20261120-AAAAA"})["decision"] is None
