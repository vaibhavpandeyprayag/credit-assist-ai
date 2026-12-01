"""A decided application (approved, reverted, rejected) is not shown or counted as "referred to underwriter"."""
from app.services import application as a
from app.services import report_pdf

DECIDED = (a.STATUS_APPROVED, a.STATUS_REVERTED, a.STATUS_REJECTED)


def doc(status: str, outcome: str = "Refer to underwriter") -> dict:
    return {"_id": "APP-1", "number": "APP-1", "status": status, "eligibility_result": {"outcome": outcome}}


def test_decided_hides_referred_in_lists():
    for status in DECIDED:
        assert a.shown_outcome("Refer to underwriter", status) is None
        assert a._row(doc(status))["outcome"] is None


def test_report_always_shows_the_eligibility_outcome():
    for status in (*DECIDED, a.STATUS_SUBMITTED):
        assert report_pdf.view(doc(status))["outcome"] == "Refer to underwriter"


def test_awaiting_review_still_referred():
    assert a._row(doc(a.STATUS_SUBMITTED))["outcome"] == "Refer to underwriter"


def test_other_outcomes_unchanged():
    for status in DECIDED:
        assert a._row(doc(status, "Eligible"))["outcome"] == "Eligible"


def test_dashboard_counts_only_awaiting_review_as_referred(monkeypatch):
    rows = [a._row(doc(s)) for s in (*DECIDED, a.STATUS_SUBMITTED)]
    monkeypatch.setattr(a, "submitted_by", lambda username: rows)
    counts = a.dashboard("rm1")["counts"]
    assert counts["referred"] == 1
    assert (counts["approved"], counts["reverted"], counts["rejected"]) == (1, 1, 1)
