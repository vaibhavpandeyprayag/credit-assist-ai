"""The underwriter's review of a submitted application (plain service, not an agent).

Everything here is computed in code from the saved application, so the analytics chat, the decision buttons and
the Relationship Manager's revert follow-up all work from the same list:

    open_items(app)        what still needs the underwriter: the items needing attention (report_pdf.view, not
                           printed in the report) whose status is Unknown or Refer, plus the analysis guide's findings (its own steps that are not Pass,
                           saved with the application). Each has a short reason, what the RM must do to clear it,
                           and whether the underwriter may pass it on their own authority (and why, in the policy's
                           or the guide's terms; a guide finding without a waiver indicator counts as waivable).
    approval(app)          the open items split into those the underwriter may pass ("waive") and those the policy
                           does not let them waive ("blocking": the application has to go back to the RM).
    approval_note(app, n)  the approval summary: the items passed on the underwriter's authority.
    revert_note(app, n)    the remark for the RM: one line per open item, saying what to provide or correct.

Checks the underwriter already allowed have status Pass, and values they verified are not open, so neither is
ever listed.
"""
from __future__ import annotations

from typing import Any

from app.services.report_pdf import guide_steps, view

OPEN_STATUSES = ("Unknown", "Refer")

# First lines of the generated notes; re-drafting cuts the note at them, so it never repeats an earlier summary.
REVERT_HEAD = "Please resolve the following before resubmitting:"
APPROVE_HEAD = "Passed on the underwriter's authority:"
ALL_PASS = "Every policy check passes; nothing was passed on the underwriter's authority."


def label(key: str) -> str:
    """A readable name for a field key: valuer_value_inr -> "Valuer value (INR)"."""
    words = key.removesuffix("_inr").removesuffix("_pct").replace("_", " ").strip()
    unit = " (INR)" if key.endswith("_inr") else (" (%)" if key.endswith("_pct") else "")
    return words[:1].upper() + words[1:] + unit


def waiver(row: dict[str, Any]) -> tuple[bool, str]:
    """May the underwriter pass this open check (Unknown or Refer) on their own authority? Decided by the policy's
    own terms for the rule: what happens when it is not met (outcome Fail or Refer) and whether it is waivable."""
    if row["status"] == "Refer":
        return True, "Yes: the policy refers it to the underwriter's judgement"
    # Unknown: the rule could not run because a value is missing.
    if row.get("outcome") == "Refer":
        return True, "Yes: if not met, the policy only refers it to the underwriter"
    if row.get("waivable"):
        return True, "Yes: the policy marks this rule waivable"
    return False, ("No: if not met, the policy fails the application and does not allow a waiver, "
                   "so the missing value is needed")


def _name(field: str) -> str:
    """A field description without its format hint: "OVD expiry date. Format: Date (DD-MM-YYYY)" -> "OVD expiry date"."""
    return field.split(". Format:")[0].strip()


def _check_item(shown: dict[str, Any], row: dict[str, Any], why: str) -> dict[str, Any]:
    """One open rule or cross-check. `shown` is the report's (masked) row, `row` the saved one, `why` the reason the
    attention list gives."""
    ok, waiver_text = waiver(row)
    limit = shown["limit"] or "-"
    needs = ", ".join(label(k) for k in (row.get("inputs_needed") or row.get("inputs_missing") or []))
    if row.get("face_match") is not None:  # the photo comparison has no pass mark: a person compares the photos
        reason = why + "."
        todo = ("Upload clearer copies of the photo identity document and the PAN card, so the photos can be "
                "compared again.")
    elif row["status"] == "Unknown":
        reason = (f"Can't be checked: {needs or 'a value it needs'} is not in the application"
                  + (f" (policy limit {limit})." if limit != "-" else "."))
        todo = f"Provide the {needs or 'missing value'}, with the document it comes from."
    else:  # Refer: the rule ran and the policy sends the result to the underwriter
        reason = f"{shown['value']} against the policy limit {limit}: the policy refers this to the underwriter."
        todo = f"Provide documents or an explanation that support the {shown['text'].lower()} ({shown['value']})."
    return {"kind": "check", "id": shown["rule_id"], "item": f"{shown['rule_id']} {shown['text']}",
            "value": shown["value"], "status": row["status"], "reason": reason, "todo": todo,
            "waivable": ok, "waiver": waiver_text, "citation": row.get("citation")}


def guide_waiver(step: dict[str, Any]) -> tuple[bool, str]:
    """May the underwriter pass an analysis-guide finding on their authority? Only when the guide (or the policy it
    cites) makes it decisive is it not waivable; a finding without a waivable indicator is treated as waivable."""
    w = step.get("waivable")
    if w == "no":
        return False, "No: the analysis guide makes this finding decisive, so it can't be waived"
    if w == "yes":
        return True, "Yes: the analysis guide lets the underwriter accept it"
    return True, "Yes: the analysis guide doesn't say it can't be waived"


def _guide_item(step: dict[str, Any]) -> dict[str, Any]:
    """One finding of the analysis guide (one of its own steps, e.g. HL-ANL-06 bank statement conduct)."""
    ok, waiver_text = guide_waiver(step)
    return {"kind": "guide", "id": step["step_id"], "item": f"{step['step_id']} {step['title']}", "value": "-",
            "status": step["status"], "reason": step["reason"],
            "todo": step.get("todo") or "Provide documents or an explanation that resolve this finding.",
            "waivable": ok, "waiver": waiver_text, "citation": None}


def _value_item(fact: dict[str, Any], shown: dict[str, Any]) -> dict[str, Any]:
    """One value the applicant confirmed or corrected at submission: the underwriter verifies it."""
    name, doc = _name(shown["field"]), shown["document"] or "document it came from"
    return {"kind": "value", "id": fact["key"], "item": name, "value": shown["value"], "status": "Refer",
            "reason": f"The applicant confirmed or corrected this value ({shown['value']}); verify it against the {doc}.",
            "todo": f"Confirm the {name} ({shown['value']}), or upload a clearer copy of the {doc}.",
            "waivable": True, "waiver": "Yes: you verify the value on your authority", "citation": None}


def open_items(app: dict[str, Any]) -> list[dict[str, Any]]:
    """The items needing attention with status Unknown or Refer, in the same order: the open checks, then the values
    the applicant confirmed or corrected that the underwriter has not verified, then the guide's findings."""
    v = view(app)
    shown_rules = {r["rule_id"]: r for r in v["eligibility"]["rules"]}
    rows = {r["rule_id"]: r for r in (app.get("eligibility_result") or {}).get("results", [])}
    out = []
    for a in v["attention"]:
        rule_id = a["item"].split(" ", 1)[0]
        if a["status"] in OPEN_STATUSES and rule_id in shown_rules and rule_id in rows:
            out.append(_check_item(shown_rules[rule_id], rows[rule_id], a["why"]))
    verified = {x["key"] for x in app.get("verifications") or []}
    # view() keeps the facts in the application's order, so the two lists line up.
    for fact, shown in zip(app.get("extracted_facts") or [], v["facts"]):
        if fact.get("confirmed") and fact["key"] not in verified:
            out.append(_value_item(fact, shown))
    # The analysis guide's findings (saved with the application by the analytics chat), unless waived.
    waived = {w["step_id"] for w in app.get("guide_waivers") or []}
    out += [_guide_item(s) for s in guide_steps(app) if s["step_id"] not in waived]
    return out


def approval(app: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The open items the underwriter may pass on their authority, and those the policy does not let them waive."""
    items = open_items(app)
    return {"waive": [i for i in items if i["waivable"]], "blocking": [i for i in items if not i["waivable"]]}


def _own_words(note: str) -> str:
    """The underwriter's own note, without a summary generated earlier (so re-drafting does not repeat it)."""
    text = note or ""
    for head in (REVERT_HEAD, APPROVE_HEAD, ALL_PASS):
        text = text.split(head, 1)[0]
    return text.strip()


def approval_note(app: dict[str, Any], note: str = "") -> str:
    """The approval summary recorded with the decision: the underwriter's note, then what they passed."""
    own = _own_words(note)
    waive = approval(app)["waive"]
    body = [APPROVE_HEAD, *(f"- {i['item']} ({i['status']}): {i['reason']}" for i in waive)] if waive else [ALL_PASS]
    return "\n".join(([own, ""] if own else []) + body)


def revert_note(app: dict[str, Any], note: str = "") -> str:
    """The remark for the RM: the underwriter's note, then one line per open item with what to provide or correct.
    Empty when nothing is open and the underwriter wrote nothing (they must then say what to correct)."""
    own = _own_words(note)
    items = open_items(app)
    if not items:
        return own
    body = [REVERT_HEAD, *(f"- {i['item']} ({i['status']}): {i['todo']}" for i in items)]
    return "\n".join(([own, ""] if own else []) + body)


def public(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The items as the client shows them (no citations)."""
    return [{k: i[k] for k in ("kind", "id", "item", "value", "status", "reason", "todo", "waivable", "waiver")}
            for i in items]
