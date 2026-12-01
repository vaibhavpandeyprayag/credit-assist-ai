"""The underwriter's review: open items with the policy's waiver terms, approve on authority, the generated
revert remark, and the RM's list of changes."""
import asyncio

import pytest

from app.agents.eligibility import tools as rules
from app.agents.orchestrator import analytics as chat
from app.agents.orchestrator import revert
from app.services import application, report_pdf, review

UW = {"username": "uw1", "name": "Meera Iyer", "role": "uw"}


def row(rule_id, text, status, outcome="Fail", waivable=False, needs=(), **kw):
    """One saved rule result, as the rule engine writes it."""
    return {"rule_id": rule_id, "kind": "rule", "text": text, "status": status, "outcome": outcome,
            "waivable": waivable, "value": None, "limit": 75, "operator": "<=", "value_display": "-",
            "limit_display": "75%", "inputs_missing": list(needs), "inputs_needed": list(needs), "citation": None, **kw}


def app_with(*results, facts=None):
    """An application awaiting review with these rule results and extracted facts."""
    results = list(results)
    return {"_id": "APP-1", "number": "APP-1", "status": application.STATUS_SUBMITTED, "product": {"name": "Home Loan"},
            "category": "Salaried", "details": [], "history": [], "metrics": {},
            "extracted_facts": facts or [],
            "eligibility_result": {**rules.outcome(results), "results": results, "metrics": {}, "explanation": ""}}


LTV = row("HL-ELG-17", "Loan to value", "Unknown", waivable=True, needs=["valuer_value_inr"])  # waivable by policy
FACE = row("HL-XCK-06", "Face match: identity document vs PAN card", "Refer", value_display="92% match confidence",
           face_match={"status": "compared", "confidence": 0.92})                          # the underwriter judges it
TITLE = row("HL-ELG-19", "Clear property title", "Unknown", needs=["hl_title_status"])     # not waivable
PASS = row("HL-ELG-05", "Minimum net monthly income", "Pass")
OVD = {"key": "hl_ovd_expiry_date", "description": "OVD expiry date. Format: Date (DD-MM-YYYY)", "display": "30-11-2026",
       "value": "2026-11-30", "confirmed": True, "document": "Identity and address proof (OVD)"}


def test_open_items_follow_the_policys_waiver_terms():
    items = review.open_items(app_with(LTV, FACE, TITLE, PASS, facts=[OVD]))
    assert [(i["id"], i["status"], i["waivable"]) for i in items] == [
        ("HL-ELG-17", "Unknown", True),   # waivable rule
        ("HL-XCK-06", "Refer", True),     # referred to the underwriter's judgement
        ("HL-ELG-19", "Unknown", False),  # if not met the application fails, no waiver
        ("hl_ovd_expiry_date", "Refer", True)]  # a value the underwriter verifies
    assert "Valuer value (INR)" in items[0]["reason"] and "Provide the Valuer value (INR)" in items[0]["todo"]
    assert items[3]["item"] == "OVD expiry date"  # the format hint is dropped


def test_approve_is_refused_when_an_item_cannot_be_waived(monkeypatch):
    app = app_with(LTV, TITLE)
    monkeypatch.setattr(application, "decide", lambda *a, **k: pytest.fail("must not be recorded"))
    with pytest.raises(application.DecisionError, match="HL-ELG-19"):
        asyncio.run(chat.record_decision(app, "approve", "", UW))


def test_approve_passes_the_waivable_items_on_authority(monkeypatch):
    app = app_with(LTV, FACE, PASS, facts=[OVD])
    got = {}

    def decide(number, decision, reason, user, **kw):
        got.update(decision=decision, reason=reason, **kw)
        return {**app, "status": application.STATUS_APPROVED}

    async def explain(result):
        return "Re-explained."

    monkeypatch.setattr(application, "decide", decide)
    monkeypatch.setattr(chat.eligibility, "explain", explain)
    asyncio.run(chat.record_decision(app, "approve", "", UW))
    waived = got["waived"]
    assert [a["rule_id"] for a in waived["allowances"]] == ["HL-ELG-17", "HL-XCK-06"]
    assert [v["key"] for v in waived["verifications"]] == ["hl_ovd_expiry_date"]
    assert waived["eligibility_result"]["outcome"] == "Eligible"  # every check now passes, marked as allowed
    assert got["reason"].startswith(review.APPROVE_HEAD) and "HL-XCK-06" in got["reason"]


def test_a_verified_value_is_no_longer_open():
    app = app_with(PASS, facts=[OVD])
    app["verifications"] = [application.new_verification(review.open_items(app)[0], UW)]
    assert review.open_items(app) == [] and report_pdf.view(app)["attention"] == []
    assert report_pdf.view(app)["facts"][0]["verified_by"] == "Meera Iyer"


def test_revert_remark_lists_what_the_rm_must_do_and_keeps_the_issues(monkeypatch):
    app = app_with(LTV, TITLE, facts=[OVD])
    note = review.revert_note(app, "Please also send 6 months of salary slips.")
    lines = note.splitlines()
    assert lines[0] == "Please also send 6 months of salary slips." and review.REVERT_HEAD in note
    assert sum(line.startswith("- ") for line in lines) == 3  # one line per open item
    assert review.revert_note(app, note) == note  # regenerating does not repeat the list
    got = {}
    monkeypatch.setattr(application, "decide", lambda n, d, r, u, **kw: got.update(kw) or app)
    asyncio.run(chat.record_decision(app, "revert", note, UW))
    assert [i["id"] for i in got["issues"]] == ["HL-ELG-17", "HL-ELG-19", "hl_ovd_expiry_date"]


def test_chat_offers_a_revert_when_approve_is_blocked():
    events = asyncio.run(_collect(chat._confirm_card(app_with(LTV, TITLE), "approve", "", "approve it")))
    text = "".join(d.get("delta", "") for k, d in events if k == "token")
    card = next(d["block"] for k, d in events if k == "block" and d["block"]["type"] == "decision")
    assert "can't approve this on your authority" in text and "HL-ELG-19" in text
    assert card["decision"] == "revert" and review.REVERT_HEAD in card["reason"]


def test_an_allowance_is_refused_when_the_policy_does_not_allow_a_waiver():
    events = chat._allow_card(app_with(TITLE), "HL-ELG-19", "title is fine")
    assert "can't let" in "".join(d.get("delta", "") for k, d in events if k == "token")
    assert not any(k == "block" for k, _ in events)


def test_rm_gets_a_list_of_changes():
    rec = {"requests": [{"id": "a", "label": "Valuer value", "kind": "value"}],
           "values": {"a": {"display": "₹85,00,000"}},
           # The first file matched no request: it stays on the record but is not a change.
           "documents": [{"name": "PropertyAgreement.pdf", "request_ids": [], "values": []},
                         {"name": "Valuation.pdf", "request_ids": [], "values": ["a"]}],
           "eligibility_before": {"outcome": "Refer to underwriter"}}
    check = {"changes": {"values": [{"label": "Valuer value", "before": "Not provided", "after": "₹85,00,000"}],
                         "rules": [{"rule_id": "HL-ELG-17", "text": "Loan to value", "before": "Unknown", "after": "Pass"}]},
             "result": {"outcome": "Eligible"}}
    assert revert._changes(rec, check) == [
        ["Valuer value", "Not provided", "₹85,00,000"], ["Document: Valuation.pdf", "-", "Uploaded"],
        ["HL-ELG-17 Loan to value", "Unknown", "Pass"], ["Eligibility outcome", "Refer to underwriter", "Eligible"]]


async def _collect(gen):
    return [e async for e in gen]


# ---------- the analysis guide's findings ----------
def with_guide(app, *steps):
    """The application with guide findings saved for its current version (so no review runs)."""
    return {**app, "guide_findings": {"guide": "AP01", "items": list(steps), "basis": chat._basis(app)}}


BANK = {"step_id": "HL-ANL-06", "title": "Bank statement conduct", "status": "Unknown",
        "reason": "The statement covers 92 days; the guide needs 6 months.", "todo": "Upload 6 months of bank statements.",
        "waivable": "not stated"}
FLAG = {"step_id": "HL-ANL-10", "title": "Red flags", "status": "Fail", "reason": "A High severity flag is open.",
        "todo": "Explain the cheque bounces.", "waivable": "no"}


def test_guide_findings_are_open_items_and_waivable_unless_the_guide_says_no():
    items = review.open_items(with_guide(app_with(PASS), BANK, FLAG))
    assert [(i["kind"], i["id"], i["waivable"]) for i in items] == [("guide", "HL-ANL-06", True),  # not stated
                                                                     ("guide", "HL-ANL-10", False)]
    assert items[0]["todo"] == "Upload 6 months of bank statements."
    # The attention list (not printed in the report) has them too.
    assert [a["item"] for a in report_pdf.view(with_guide(app_with(PASS), BANK))["attention"]] == \
        ["HL-ANL-06 Bank statement conduct"]


def test_approve_accepts_guide_findings_on_authority_or_is_blocked_by_a_decisive_one(monkeypatch):
    got = {}
    monkeypatch.setattr(application, "decide", lambda n, d, r, u, **kw: got.update(kw) or {"status": "Approved"})
    asyncio.run(chat.record_decision(with_guide(app_with(PASS), BANK), "approve", "", UW))
    assert [w["step_id"] for w in got["waived"]["guide_waivers"]] == ["HL-ANL-06"]
    with pytest.raises(application.DecisionError, match="HL-ANL-10"):
        asyncio.run(chat.record_decision(with_guide(app_with(PASS), FLAG), "approve", "", UW))
    # Accepted findings are no longer open.
    done = {**with_guide(app_with(PASS), BANK), "guide_waivers": got["waived"]["guide_waivers"]}
    assert review.open_items(done) == []


def test_guide_review_runs_once_per_version(monkeypatch):
    calls = []

    async def findings(app):
        calls.append(app["number"])
        return {"guide": "AP01", "items": [BANK]}

    monkeypatch.setattr(chat.analytics, "guide_findings", findings)
    app = asyncio.run(chat.with_guide_review(app_with(PASS)))
    assert [i["id"] for i in review.open_items(app)] == ["HL-ANL-06"]
    asyncio.run(chat.with_guide_review(app))  # same version: saved findings are used
    resubmitted = {**app, "resubmitted_at": "2026-11-28T10:00:00Z", "reverts": [{"n": 1}]}
    asyncio.run(chat.with_guide_review(resubmitted))  # a new version is reviewed again
    assert calls == ["APP-1", "APP-1"]
