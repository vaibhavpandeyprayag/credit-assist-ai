"""The revert follow-up: request planning and validation in code, and one full revert -> answer -> resubmit
cycle through the orchestrator with the database and the LLM replaced by fakes."""
import asyncio
import copy
from datetime import datetime, timezone

import pymupdf
import pytest

from app.agents.orchestrator import revert
from app.agents.qna.analytics import application_context
from app.agents.revert_follower import agent as follower
from app.agents.revert_follower import tools
from app.agents.revert_follower.schemas import RequestItem
from app.services import application, report_pdf
from app.specs.models import ProductSpec

CATALOG = {"property_value_inr": {"label": "Market value of the property", "type": "amount", "allowed_values": [],
                                  "current": None, "where": "detail"}}


def item(**kw) -> RequestItem:
    base = {"id": "x", "label": "X", "kind": "value", "type": "text", "key": None, "allowed_values": [],
            "asked_because": "", "rule_ids": []}
    return RequestItem(**{**base, **kw})


# ---------- tools ----------
def test_plan_keeps_only_catalog_keys_and_their_type():
    out = tools.clean_plan([item(id="pv", label="Property value", type="text", key="property_value_inr"),
                            item(id="made_up", label="Other", key="no_such_key"),
                            item(id="pv", label="Valuation report", kind="document", key="property_value_inr")],
                           CATALOG, "Provide LTV details")
    assert [(r["id"], r["kind"], r["type"], r["key"]) for r in out] == [
        ("pv", "value", "amount", "property_value_inr"), ("made_up", "value", "text", None),
        ("pv_x", "document", "text", None)]


def test_empty_plan_falls_back_to_one_free_text_request():
    out = tools.clean_plan([], {}, "Provide LTV details")
    assert len(out) == 1 and out[0]["type"] == "text" and out[0]["asked_because"] == "Provide LTV details"


def test_plan_is_capped():
    assert len(tools.clean_plan([item(id=f"i{n}") for n in range(20)], {}, "r")) == tools.MAX_ITEMS


@pytest.mark.parametrize("kind,raw,value", [("amount", "85 lakh", 8500000.0), ("amount", "₹1,20,00,000", 12000000.0),
                                            ("percent", "72%", 72.0), ("integer", "36", 36),
                                            ("date", "15-01-2026", "2026-01-15")])
def test_validate_values(kind, raw, value):
    ok, v, _ = tools.validate({"label": "Value", "type": kind, "allowed_values": []}, raw)
    assert ok and v == value


def test_validate_rejects_with_a_message():
    ok, _, message = tools.validate({"label": "Property value", "type": "amount", "allowed_values": []}, "unknown")
    assert not ok and "number" in message
    ok, v, _ = tools.validate({"label": "Status", "type": "enum", "allowed_values": ["Clear", "Encumbered"]}, "clear")
    assert ok and v == "Clear"


def test_missing_counts_documents_by_file():
    reqs = [{"id": "pv", "kind": "value"}, {"id": "report", "kind": "document"}]
    assert [r["id"] for r in tools.missing(reqs, {}, [])] == ["pv", "report"]
    assert tools.missing(reqs, {"pv": {}}, [{"name": "v.pdf", "request_ids": ["report"]}]) == []


def test_document_values_need_their_source_text():
    assert tools.snippet_found("Market value: Rs. 25,00,000", "VALUATION\nMarket value: Rs. 25,00,000\n", True)
    assert not tools.snippet_found("Market value: Rs. 99,00,000", "Market value: Rs. 25,00,000", True)


# ---------- the LTV case: the agreement value is in the application, the valuer's value is not ----------
SPEC = ProductSpec.model_validate({
    "corpus_hash": "test",
    "product": {"source_chunk_id": "c1", "product_id": "home_loan", "name": "Home Loan", "description": "d"},
    "category": {"source_chunk_id": "c1", "name": "Salaried", "definition": "d"},
    "details": [
        {"source_chunk_id": "c1", "key": "proposed_loan_inr", "question": "How much do you want to borrow?",
         "type": "amount", "allowed_values": [], "min_value": None, "max_value": None, "asked_when": "true"}],
    "documents": [{"source_chunk_id": "c1", "doc_id": "HL-DOC-09", "name": "Sale agreement",
                   "required_for": ["All categories"], "validity": "", "condition": "true", "hint": "",
                   "fields": [{"source_chunk_id": "c1", "key": "agreement_value_inr", "description": "Agreement value",
                               "type": "amount", "format": "", "purpose": "", "allowed_values": [],
                               "aggregate": None}]}],
    "external_fields": [], "cross_checks": [], "slabs": [],
    "metrics": [
        {"source_chunk_id": "c1", "key": "property_value_for_ltv_inr", "formula": "min(agreement_value_inr, valuer_value_inr)",
         "inputs": ["agreement_value_inr", "valuer_value_inr"], "unit": "INR", "rounding": None},
        {"source_chunk_id": "c1", "key": "ltv_pct", "formula": "proposed_loan_inr / property_value_for_ltv_inr * 100",
         "inputs": ["proposed_loan_inr", "property_value_for_ltv_inr"], "unit": "%", "rounding": 2}],
    # Waivable, as in the bank's Home Loan policy: so the underwriter may let it pass on their authority.
    "rules": [{"source_chunk_id": "c1", "rule_id": "HL-ELG-17", "text": "Loan to value", "outcome": "Fail",
               "condition": "ltv_pct <= 75", "waivable": True}],
})
REVERT_AT = datetime(2026, 11, 25, 11, 25, tzinfo=timezone.utc)
RM = {"username": "rm1", "name": "Aarav Shah", "role": "rm"}
VALUES = {"proposed_loan_inr": 1500000, "agreement_value_inr": 8500000}


def test_unknown_check_is_traced_to_the_input_nobody_provided():
    from app.agents.eligibility import agent as eligibility
    result = eligibility.evaluate(SPEC, {"proposed_loan_inr": 1500000},
                                  {"agreement_value_inr": {"value": 8500000}}, {})
    row = result["results"][0]
    assert row["status"] == "Unknown"
    assert row["inputs_missing"] == ["ltv_pct"] and row["inputs_needed"] == ["valuer_value_inr"]


def test_keyless_request_for_a_check_gets_the_input_it_needs():
    cat = revert.catalog(SPEC, {"details": [], "extracted_facts": []})
    unknown = [{"rule_id": "HL-ELG-17", "text": "Loan to value", "keys": ["valuer_value_inr"]}]
    # What the model planned for this application before the fix: a value with no key.
    out = tools.clean_plan([item(id="property_value_for_ltv", label="Property value for LTV", type="amount",
                                 rule_ids=["HL-ELG-17"])], cat, "Provide LTV details", unknown)
    assert out[0]["key"] == "valuer_value_inr" and out[0]["type"] == "amount"


def test_targeted_check_inputs_are_all_asked():
    cat = revert.catalog(SPEC, {"details": [], "extracted_facts": []})
    unknown = [{"rule_id": "HL-ELG-17", "text": "Loan to value", "keys": ["valuer_value_inr"]}]
    # The model asked only for a valuation report: the valuer's value is added in code.
    plan = tools.clean_plan([item(id="report", label="Valuation report", kind="document", rule_ids=["HL-ELG-17"])],
                            cat, "Provide LTV details", unknown)
    out = tools.complete_plan(plan, unknown, cat)
    assert [(r["kind"], r["key"]) for r in out] == [("document", None), ("value", "valuer_value_inr")]
    assert tools.complete_plan(plan, [], cat) == plan  # nothing targeted, nothing added


@pytest.fixture
def db(monkeypatch):
    """One reverted application kept in memory instead of MongoDB."""
    app = {"_id": "APP-20000101-TEST1", "number": "APP-20000101-TEST1", "status": application.STATUS_REVERTED,
           "submitted_at": REVERT_AT, "product": SPEC.product.model_dump(), "category": "Salaried",
           "details": [{"key": "proposed_loan_inr", "question": "How much do you want to borrow?",
                        "value": 1500000, "display": "₹15,00,000"}],
           "extracted_facts": [{"key": "agreement_value_inr", "description": "Agreement value", "value": 8500000,
                                "display": "₹85,00,000", "confidence": 0.95, "doc_id": "HL-DOC-09",
                                "document": "Sale agreement", "page": 1, "method": "llm", "confirmed": False}],
           "external_data": {},
           # Saved before inputs were traced through formulas: only the metric is listed as missing.
           "eligibility_result": {"outcome": "Refer to underwriter", "attention": ["HL-ELG-17"], "results": [
               {"rule_id": "HL-ELG-17", "text": "Loan to value", "status": "Unknown", "value_display": "-",
                "limit_display": "-", "operator": None, "waivable": False, "inputs_missing": ["ltv_pct"],
                "citation": None}]},
           "decision": {"decision": "revert", "status": application.STATUS_REVERTED, "at": REVERT_AT,
                        "reason": "Photo comparison is fine. Provide LTV details.",
                        "by": {"username": "uw1", "name": "Meera Iyer", "role": "uw"}},
           "history": [application.event("Submitted", application.STATUS_SUBMITTED, RM, at=REVERT_AT)]}
    store = {"app": app, "planned_with": None}

    def start(number, record):
        if not any(r["n"] == record["n"] for r in store["app"].get("reverts", [])):
            store["app"].setdefault("reverts", []).append(copy.deepcopy(record))
        return copy.deepcopy(store["app"])

    def save(number, n, fields, messages):
        r = next(r for r in store["app"]["reverts"] if r["n"] == n)
        if r["status"] == application.REVERT_OPEN:
            r.update(copy.deepcopy(fields))
        r["messages"] += copy.deepcopy(messages)

    def resubmit(number, n, updates, revert_fields, note, user):
        a = store["app"]
        r = next(r for r in a["reverts"] if r["n"] == n)
        if a["status"] != application.STATUS_REVERTED or r["status"] != application.REVERT_OPEN:
            raise application.DecisionError("no longer reverted")
        a.update(copy.deepcopy(updates), status=application.STATUS_SUBMITTED, decision=None)
        r.update(copy.deepcopy(revert_fields), status=application.REVERT_RESUBMITTED,
                 resubmitted_at=datetime.now(timezone.utc), resubmitted_by=user)
        a["history"].append(application.event(application.EVENT_RESUBMITTED, application.STATUS_SUBMITTED, user, note))
        return copy.deepcopy(a)

    async def spec(product_id, category):
        return SPEC

    async def plan(text, reason, catalog, formulas=None, unknown=None):
        # The model's answer that caused the bug (one keyless value), through the real cleaning in code.
        store["planned_with"] = unknown
        items = [item(id="property_value_for_ltv", label="Property value for LTV", type="amount",
                      rule_ids=["HL-ELG-17"], asked_because="Provide LTV details.")]
        return tools.complete_plan(tools.clean_plan(items, catalog, reason, unknown), unknown or [], catalog)

    async def read_message(message, requests, values):
        first = next(r["id"] for r in requests if r["kind"] == "value")
        found, problems = follower._take(requests, {first: message}, {"source": "message", "confidence": 1.0})
        return found, problems, False

    async def explain(result):
        return "Re-checked."

    monkeypatch.setattr(application, "start_revert", start)
    monkeypatch.setattr(application, "save_revert", save)
    monkeypatch.setattr(application, "resubmit", resubmit)
    monkeypatch.setattr(revert.compiler, "compile_spec", spec)
    monkeypatch.setattr(revert, "application_context", lambda app: "APPLICATION DATA")
    monkeypatch.setattr(follower, "plan", plan)
    monkeypatch.setattr(follower, "read_message", read_message)
    monkeypatch.setattr(revert.eligibility, "explain", explain)
    return store


def turn(store, message="", action=None) -> list:
    async def go():
        return [e async for e in revert.run(copy.deepcopy(store["app"]), RM, message, action)]
    return asyncio.run(go())


def text_of(events) -> str:
    return "".join(d.get("delta", "") for k, d in events if k == "token")


def blocks(events, kind) -> list:
    return [d["block"] for k, d in events if k == "block" and d["block"]["type"] == kind]


def test_revert_cycle(db):
    # First open of the Action tab: the planner is told LTV needs the valuer's value, and the request is
    # tied to that field.
    events = turn(db, action={"type": "start", "label": ""})
    assert db["planned_with"] == [{"rule_id": "HL-ELG-17", "text": "Loan to value", "keys": ["valuer_value_inr"]}]
    rec = db["app"]["reverts"][0]
    assert rec["n"] == 1 and rec["status"] == "open" and rec["session_id"].startswith("rv")
    assert [r["key"] for r in rec["requests"]] == ["valuer_value_inr"]
    assert "Provide LTV details" in text_of(events) and "Property value for LTV" in text_of(events)
    assert blocks(events, "progress")[0]["done"] == 0
    assert rec["messages"] and all(m["role"] == "assistant" for m in rec["messages"])

    # Opening the tab again starts nothing new.
    assert turn(db, action={"type": "start", "label": ""}) == [] and len(db["app"]["reverts"]) == 1

    # An invalid answer is refused with what to send instead.
    events = turn(db, "not sure yet")
    assert "please give a number" in text_of(events) and not db["app"]["reverts"][0]["values"]

    # The answer is kept on the revert record and eligibility is re-checked with it and shown, then resubmission
    # is offered. The application itself is not changed until the RM resubmits.
    events = turn(db, "80 lakh")
    app = db["app"]
    rec = app["reverts"][0]
    assert rec["values"]["property_value_for_ltv"]["value"] == 8000000.0
    assert app["status"] == application.STATUS_REVERTED  # not resubmitted yet...
    assert "valuer_value_inr" not in {f["key"] for f in app["extracted_facts"]}  # ...so not in the application
    assert app["eligibility_result"]["outcome"] == "Refer to underwriter"  # as the underwriter reverted it
    assert rec["originals"] == {"valuer_value_inr": "Not provided"}
    assert "Noted for the application: Property value for LTV: Not provided → ₹80,00,000" in text_of(events)
    shown, ready = blocks(events, "result_card")
    assert shown["title"] == "Eligibility" and shown["outcome"] == "Eligible"
    assert {"label": "When reverted", "value": "Refer to underwriter"} in shown["fields"]
    assert blocks(events, "table")[0]["rows"] == [["HL-ELG-17 Loan to value", "Unknown", "Pass"]]
    assert ready["title"] == "Ready to resubmit"
    assert {"label": "Eligibility when reverted", "value": "Refer to underwriter"} in ready["fields"]
    assert blocks(events, "buttons")[0]["buttons"][0]["action"]["type"] == "submit_revert"
    order = [d["block"]["type"] for k, d in events if k == "block" and d["block"]["type"] in ("result_card", "buttons")]
    assert order == ["result_card", "result_card", "buttons"]  # eligibility shown before the resubmit offer

    # A correction replaces the value on the revert record; the "before" stays the value from before the revert,
    # and the application is still unchanged.
    turn(db, "75 lakh")
    app = db["app"]
    assert app["reverts"][0]["values"]["property_value_for_ltv"]["value"] == 7500000.0
    assert "valuer_value_inr" not in {f["key"] for f in app["extracted_facts"]}
    assert app["reverts"][0]["originals"] == {"valuer_value_inr": "Not provided"}
    turn(db, "80 lakh")

    # Resubmit: same application, new value, LTV computed, history, revert record closed.
    events = turn(db, action={"type": "submit_revert", "label": "Resubmit to underwriter"})
    app = db["app"]
    assert ("resubmitted", {"status": application.STATUS_SUBMITTED}) in events
    assert app["status"] == application.STATUS_SUBMITTED and app["decision"] is None
    facts = {f["key"]: f for f in app["extracted_facts"]}
    assert facts["valuer_value_inr"]["value"] == 8000000.0 and facts["valuer_value_inr"]["method"] == "revert"
    assert facts["agreement_value_inr"]["value"] == 8500000  # unchanged
    result = app["eligibility_result"]
    assert result["metrics"]["property_value_for_ltv_inr"] == 8000000.0 and result["metrics"]["ltv_pct"] == 18.75
    assert result["outcome"] == "Eligible" and result["results"][0]["status"] == "Pass"
    assert app["history"][-1]["event"] == application.EVENT_RESUBMITTED
    rec = app["reverts"][0]
    assert rec["status"] == "resubmitted"
    assert rec["eligibility_before"]["outcome"] == "Refer to underwriter" and rec["eligibility_after"]["outcome"] == "Eligible"
    assert [(c["rule_id"], c["before"], c["after"]) for c in rec["changes"]["rules"]] == [("HL-ELG-17", "Unknown", "Pass")]
    assert rec["changes"]["values"][0]["before"] == "Not provided"
    assert rec["messages"][-1]["text"].startswith("Done.")

    # A second resubmission is refused; the Action tab shows the finished conversation read-only.
    assert "isn't reverted" in text_of(turn(db, action={"type": "submit_revert", "label": "Resubmit"}))
    shown = revert.public(app)
    assert not shown["can_follow_up"] and not shown["open"] and shown["messages"]

    # Report (web and PDF) and the underwriter's analytics context include the revert.
    v = report_pdf.view(app)["reverts"][0]
    assert v["resubmitted"] and v["reason"].startswith("Photo comparison")
    assert v["items"][0]["value"].startswith("₹80,00,000") and v["items"][0]["source"] == "typed by the Relationship Manager"
    pdf = " ".join("".join(p.get_text() for p in pymupdf.open("pdf", report_pdf.render(app))).split())
    assert "Reverts and responses" in pdf and "Revert 1" in pdf
    ctx = application_context(app)
    assert "Revert 1" in ctx and "Provide LTV details" in ctx and "Unknown -> Pass" in ctx


def test_report_names_the_input_an_unknown_check_needs():
    from app.agents.eligibility import agent as eligibility
    result = eligibility.evaluate(SPEC, {"proposed_loan_inr": 1500000}, {"agreement_value_inr": {"value": 8500000}}, {})
    app = {"number": "APP-1", "status": application.STATUS_SUBMITTED, "eligibility_result": result}
    rule = report_pdf.view(app)["eligibility"]["rules"][0]
    assert rule["needs"] == ["valuer_value_inr"]
    assert "cannot run without: valuer_value_inr" in application_context(app)


# ---------- the underwriter lets a check pass without its value ----------
UW = {"username": "uw1", "name": "Meera Iyer", "role": "uw"}


def awaiting_app() -> dict:
    """Awaiting review with LTV Unknown (valuer's value missing) and the face match Refer."""
    from app.agents.eligibility import agent as eligibility
    result = eligibility.evaluate(SPEC, {"proposed_loan_inr": 1500000}, {"agreement_value_inr": {"value": 8500000}}, {})
    result["results"].append({"rule_id": "HL-XCK-06", "text": "Face match: identity document vs PAN card",
                              "status": "Refer", "value_display": "92% match confidence", "limit_display": "-",
                              "operator": None, "waivable": False, "inputs_missing": [], "citation": None})
    result = eligibility.allow(result, [])
    return {"_id": "APP-1", "number": "APP-1", "status": application.STATUS_SUBMITTED, "product": {"name": "Home Loan"},
            "category": "Salaried", "details": [], "extracted_facts": [], "eligibility_result": result,
            "history": []}


def test_allowance_passes_unknown_and_refer_but_never_a_fail():
    from app.agents.eligibility import agent as eligibility
    result = awaiting_app()["eligibility_result"]
    assert result["outcome"] == "Refer to underwriter"
    a = application.new_allowance(result["results"][0], "valuer value is 80 lakh", UW)
    assert a["needs"] == ["valuer_value_inr"] and a["status_before"] == "Unknown"
    out = eligibility.allow(result, [a])
    row = out["results"][0]
    assert row["status"] == "Pass" and row["status_engine"] == "Unknown"
    assert row["allowed_by"]["by"]["name"] == "Meera Iyer" and row["allowed_by"]["note"] == "valuer value is 80 lakh"
    assert out["outcome"] == "Refer to underwriter" and out["attention"] == ["HL-XCK-06"]  # face match still open
    both = eligibility.allow(result, [a, application.new_allowance(result["results"][1], "photo is fine", UW)])
    assert both["outcome"] == "Eligible" and both["attention"] == []
    failed = {**result, "results": [{**result["results"][0], "status": "Fail"}]}
    assert eligibility.allow(failed, [a])["results"][0]["status"] == "Fail"


def test_underwriter_allows_a_check_from_the_analytics_chat(monkeypatch):
    from app.agents.orchestrator import analytics as chat
    app = awaiting_app()
    recorded = {}

    def allow_check(number, allowance, result, user):
        recorded.update(allowance=allowance, result=result)
        return {**app, "eligibility_result": result, "allowances": [allowance]}

    async def explain(result):
        return "Explained."

    async def intent(app_, message, history):
        from app.agents.qna.schemas import AllowIntent
        return AllowIntent(allow=True, rule_id="HL-ELG-17", note="valuer value is 80 lakh, pass HL-ELG-17")

    async def no_decision(message, history):
        from app.agents.qna.schemas import DecisionIntent
        return DecisionIntent(intent="question", reason="")

    monkeypatch.setattr(application, "allow_check", allow_check)
    monkeypatch.setattr(chat.eligibility, "explain", explain)
    monkeypatch.setattr(chat.analytics, "allow_intent", intent)
    monkeypatch.setattr(chat.analytics, "decision_intent", no_decision)

    async def go(message="", action=None):
        return [e async for e in chat.run(app, message, [], UW, action)]

    # The instruction gives a confirmation card; nothing is recorded yet.
    events = asyncio.run(go("The valuer value is 80 lakh, pass HL-ELG-17"))
    card = blocks(events, "allowance")[0]
    assert card["rule_id"] == "HL-ELG-17" and card["needs"] == ["valuer_value_inr"] and not recorded
    assert "stays empty" in text_of(events)

    # Confirm: the check passes with the marker; no field value is written.
    events = asyncio.run(go(action={"type": "confirm_allow", "rule_id": "HL-ELG-17", "note": card["note"],
                                    "label": "Confirm"}))
    assert ("decided", {"status": application.STATUS_SUBMITTED, "decision": None}) in events
    row = recorded["result"]["results"][0]
    assert row["status"] == "Pass" and row["allowed_by"]["by"]["name"] == "Meera Iyer"
    assert recorded["allowance"]["note"] == "valuer value is 80 lakh, pass HL-ELG-17"
    assert app["extracted_facts"] == [] and "valuer_value_inr" not in str(app["details"])

    # The report and the analytics context show the marker.
    doc = {**app, "eligibility_result": recorded["result"], "allowances": [recorded["allowance"]]}
    rule = report_pdf.view(doc)["eligibility"]["rules"][0]
    assert rule["status"] == "Pass" and rule["allowed"]["by"] == "Meera Iyer" and rule["allowed"]["status_engine"] == "Unknown"
    assert "ALLOWED BY UNDERWRITER Meera Iyer" in application_context(doc)
    pdf = " ".join("".join(p.get_text() for p in pymupdf.open("pdf", report_pdf.render(doc))).split())
    assert "Allowed by underwriter (Meera Iyer)" in pdf

    # A check that is not open is refused without a card.
    events = asyncio.run(go(action={"type": "confirm_allow", "rule_id": "HL-ELG-99", "note": "", "label": "Confirm"}))
    assert "Nothing was changed" in text_of(events)


def test_allowances_survive_a_later_recheck():
    # LTV allowed by the underwriter; a later re-check (after another revert) still finds the valuer's value
    # missing, so the engine says Unknown again, and the allowance keeps it passed with its marker.
    app = {**awaiting_app(), "status": application.STATUS_REVERTED,
           "details": [{"key": "proposed_loan_inr", "value": 1500000}],
           "extracted_facts": [{"key": "agreement_value_inr", "value": 8500000}]}
    app["allowances"] = [application.new_allowance(app["eligibility_result"]["results"][0], "ok", UW)]
    result = asyncio.run(revert.recheck(app, SPEC, {"requests": [], "values": {}}, explain=False))["result"]
    row = result["results"][0]
    assert row["status"] == "Pass" and row["status_engine"] == "Unknown" and row["allowed_by"]["note"] == "ok"


def test_allow_intent_needs_an_instruction_word(monkeypatch):
    from app.agents.qna import analytics as qa

    async def must_not_call(*a, **k):
        raise AssertionError("no model call for an ordinary question")

    monkeypatch.setattr(qa.llm, "structured", must_not_call)
    assert asyncio.run(qa.allow_intent(awaiting_app(), "What are the values still missing?", [])).allow is False
    assert asyncio.run(qa.allow_intent({"eligibility_result": {"results": []}}, "pass it", [])).allow is False
