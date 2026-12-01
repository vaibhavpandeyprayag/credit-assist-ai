"""The application report PDF (PyMuPDF HTML Story, the library the existing application_pdf.py used).

Contents: application number and date; product and category; applicant details; collected details;
documents with assigned files; extracted fields (value, confidence, document, page); bank statement
transactions; eligibility table with citations; each revert with what
was asked and provided; the application's history (submission and status changes); a line that the result
is preliminary. Every value is HTML-escaped (extracted text is untrusted) and PAN / account numbers are masked.
"""
from __future__ import annotations

import html
import io
from datetime import date, datetime, timezone
from typing import Any

import pymupdf

from app.services.formatting import indian_digits, mask

PAGE = pymupdf.paper_rect("a4")
MARGIN = 34
TOP = 46
BODY = pymupdf.Rect(MARGIN, TOP, PAGE.width - MARGIN, PAGE.height - 40)
PRIMARY, DEEP, CHARCOAL, LINE = "#1E8BC3", "#0C6B9B", "#3B3B3B", "#CFCFCF"
STATUS_COLOUR = {"Pass": "#065F46", "Fail": "#991B1B", "Refer": "#92400E", "Unknown": "#555555",
                 "Eligible": DEEP, "Refer to underwriter": "#92400E", "Not eligible": "#B91C1C"}
DECISION_COLOUR = {"approve": "#065F46", "revert": "#92400E", "reject": "#B91C1C"}
# Thick border of the eligibility box: a lighter shade of the outcome's colour (same as the web view).
OUTCOME_BORDER = {"Eligible": "#78B9DB", "Refer to underwriter": "#FBBF24", "Not eligible": "#F87171"}
# The same box once the underwriter has approved or rejected (keyed by status, as the web view).
DECIDED_BORDER = {"Approved": "#34D399", "Rejected": "#F87171"}
PLAIN = str.maketrans({"\u2026": "...", "\u2013": "-", "\u2014": "-", "\u201c": '"', "\u201d": '"', "\u2018": "'",
                       "\u2019": "'", "\u20b9": "INR ", "\u2264": "<=", "\u2265": ">=", "\u2260": "!=",
                       "\u00a0": " ", "\u00d7": "x"})
CSS = f"""
* {{ font-family: sans-serif; }}
body {{ font-size: 8.3pt; color: {CHARCOAL}; line-height: 1.25; }}
p {{ margin: 1.5pt 0; }}
table {{ border-collapse: collapse; width: 100%; }}
.grid th {{ text-align: left; font-weight: bold; font-size: 7.6pt; color: {DEEP}; border-bottom: 1.2px solid {PRIMARY}; }}
.grid th, .grid td {{ border: 0.6px solid {LINE}; padding: 2.5pt 3.5pt; vertical-align: top; }}
.facts td {{ border: 0.6px solid {LINE}; padding: 4pt 5pt; vertical-align: top; }}
.k {{ font-size: 6.8pt; color: #6B6B6B; }}
.v {{ font-size: 9pt; font-weight: bold; }}
.sec {{ margin: 14pt 0 5pt 0; }}
.sec td {{ border-left: 3.5pt solid {PRIMARY}; border-bottom: 0.8px solid {PRIMARY}; padding: 3pt 6pt;
           font-size: 10.5pt; font-weight: bold; color: {DEEP}; }}
.muted {{ color: #6B6B6B; }}
.small {{ font-size: 7.2pt; }}
.note {{ border: 0.6px solid {LINE}; border-left: 2.5pt solid {PRIMARY}; padding: 5pt; margin-top: 10pt; }}
"""


def _e(v: Any) -> str:
    return html.escape(mask(str(v)).translate(PLAIN))


def _when(v: Any) -> str:
    if isinstance(v, datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        return v.strftime("%d %b %Y, %H:%M UTC")
    return _e(v or "")


def _grid(head: list[str], rows: list[list[str]]) -> str:
    th = "".join(f"<th>{_e(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="grid"><tr>{th}</tr>{body}</table>'


def _section(n: int, title: str) -> str:
    return f'<table class="sec"><tr><td>{n}. {_e(title)}</td></tr></table>'


def _status(s: str) -> str:
    return f'<b style="color:{STATUS_COLOUR.get(s, CHARCOAL)}">{_e(s)}</b>'


def _cite(c: dict[str, Any] | None) -> str:
    if not c:
        return "-"
    where = " | ".join(str(x) for x in (c.get("section"), f"p. {c['page']}" if c.get("page") else None) if x)
    return f"{_e(c.get('source') or '')}<br/><span class='small muted'>{_e(where)}</span>"


def _pct(v: Any) -> str:
    return f"{round(v * 100)}%" if isinstance(v, (int, float)) else "-"


PRELIMINARY = ("This result is preliminary and subject to underwriter review.",
               "Figures were computed by the rule engine from the policy documents, the applicant's answers, the "
               "uploaded documents and external data.")


def _m(v: Any) -> str:
    """A value as text, masked (PAN / account numbers)."""
    return mask(str(v)) if v is not None else ""


def _amount(v: Any) -> str:
    """3100.0 -> '3,100.00' (Indian grouping, two decimals); empty when there is no amount."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return ""
    cents = round(abs(v) * 100)
    return ("-" if v < 0 else "") + indian_digits(cents // 100, 0) + f".{cents % 100:02d}"


def _day(iso: Any) -> str:
    try:
        return date.fromisoformat(str(iso)).strftime("%d %b %Y")
    except ValueError:
        return _m(iso)


ROLE_LABEL = {"rm": "Relationship Manager", "uw": "Underwriter"}


def _utc(v: Any) -> Any:
    return v.replace(tzinfo=timezone.utc) if isinstance(v, datetime) and v.tzinfo is None else v


def _history(app: dict[str, Any]) -> list[dict[str, Any]]:
    """The application's trail, oldest first. Applications saved before the history existed get their
    submission as the only entry."""
    entries = app.get("history") or [{"at": app.get("submitted_at"), "event": "Submitted",
                                      "status": app.get("status", ""), "by": app.get("submitted_by"), "note": None}]
    out = []
    for h in sorted(entries, key=lambda h: _utc(h.get("at")) or datetime.min.replace(tzinfo=timezone.utc)):
        by = h.get("by") or {}
        who = by.get("name") or ""
        if who and by.get("role"):
            who += f" ({ROLE_LABEL.get(by['role'], by['role'])})"
        out.append({"at": _utc(h.get("at")), "event": _m(h.get("event")), "status": _m(h.get("status")),
                    "by": _m(who), "note": _m(h.get("note") or "")})
    return out


def _statements(app: dict[str, Any]) -> list[dict[str, Any]]:
    """Bank statement transactions as saved at submission (masked, amounts formatted)."""
    out = []
    for s in app.get("statements", []):
        pages = s.get("pages") or []
        out.append({
            "file_name": _m(s.get("file_name")), "document": _m(s.get("doc_name") or ""),
            "pages": f"pages {pages[0]}-{pages[-1]}" if len(pages) > 1 else (f"page {pages[0]}" if pages else ""),
            "period": f"{_day(s['start'])} to {_day(s['end'])}" if s.get("start") and s.get("end") else "",
            "opening": _amount(s.get("opening")), "reliable": bool(s.get("reliable")),
            "problems": [_m(p) for p in s.get("problems", [])],
            "rows": [{"date": _day(r.get("date")), "narration": _m(r.get("narration")), "debit": _amount(r.get("debit")),
                      "credit": _amount(r.get("credit")), "balance": _amount(r.get("balance")),
                      "label": _m(r.get("label") or ""), "note": _m(r.get("note") or "")} for r in s.get("rows", [])],
        })
    return out


def view(app: dict[str, Any]) -> dict[str, Any]:
    """The report's content as data: the PDF and the web view both render exactly this.
    Every text value is masked here; renderers must still escape it."""
    e = app.get("eligibility_result") or {}
    by_doc: dict[str, list[str]] = {}
    for a in app.get("assignments", []):
        if a.get("doc_id"):
            pages = a.get("pages") or []
            where = f" (pages {pages[0]}-{pages[-1]})" if len(pages) > 1 else (f" (page {pages[0]})" if pages else "")
            by_doc.setdefault(a["doc_id"], []).append(_m(a["file_name"] + where))

    def cite(c: dict[str, Any] | None) -> dict[str, Any] | None:
        return {"source": _m(c.get("source") or ""), "section": _m(c.get("section") or ""), "page": c.get("page")} \
            if c else None

    results = e.get("results", [])
    by_id = {r["rule_id"]: r for r in results}
    face = _face(e)

    def why(r: dict[str, Any]) -> str:
        if r.get("face_match") is not None and face:
            return (f"Face match confidence {face['confidence_display']}: no automatic threshold, compare the photos"
                    if face["compared"] else face["note"] or "The photos could not be compared")
        if r.get("inputs_needed") or r.get("inputs_missing"):
            return "Missing: " + ", ".join(r.get("inputs_needed") or r["inputs_missing"])
        return "Waivable failure" if r["status"] == "Fail" else "Referred by policy"

    attention = [{"item": f"{r['rule_id']} {_m(r['text'])}", "status": r["status"], "why": why(r)}
                 for r in (by_id[i] for i in e.get("attention", []) if i in by_id)]
    # Values the underwriter verified on their authority (when approving) no longer need attention.
    verified = {x["key"]: x for x in app.get("verifications") or []}
    attention += [{"item": _m(f["description"]), "status": "Refer", "why": "Value confirmed or corrected by the applicant"}
                  for f in app.get("extracted_facts", []) if f.get("confirmed") and f["key"] not in verified]
    # The analysis guide's findings (its own steps, e.g. bank statement conduct), unless the underwriter waived them.
    waived = {w["step_id"] for w in app.get("guide_waivers") or []}
    attention += [{"item": f"{s['step_id']} {_m(s['title'])}", "status": s["status"], "why": _m(s["reason"])}
                  for s in guide_steps(app) if s["step_id"] not in waived]
    submitted = app.get("submitted_at")
    if isinstance(submitted, datetime) and submitted.tzinfo is None:
        submitted = submitted.replace(tzinfo=timezone.utc)

    return {
        "number": app["number"],
        "submitted_at": submitted,
        "status": _m(app.get("status", "")),
        # The eligibility outcome as evaluated, whatever the underwriter later decided (the status shows that).
        "outcome": e.get("outcome"),
        "product": _m((app.get("product") or {}).get("name", "")),
        "category": _m(app.get("category") or ""),
        "applicant_name": _m(app.get("applicant_name") or ""),
        "file_count": len(app.get("files", [])),
        "submitted_by": (app.get("submitted_by") or {}).get("name"),
        "applicant": [{"label": _m(a["label"]), "value": _m(a["display"]), "document": _m(a.get("document") or "")}
                      for a in app.get("applicant", [])],
        "details": [{"question": _m(d["question"]), "answer": _m(d["display"])} for d in app.get("details", [])],
        "documents": [{"name": _m(d["name"]), "reason": _m(d.get("reason", "")), "files": by_doc.get(d["doc_id"], [])}
                      for d in app.get("required_documents", [])],
        "facts": [{"field": _m(f["description"]), "value": _m(f["display"]), "confirmed": bool(f.get("confirmed")),
                   "confidence": f.get("confidence"), "document": _m(f.get("document") or ""), "page": f.get("page"),
                   "after_revert": f.get("method") == "revert",
                   # Who verified it on their authority, when approving (None if nobody did).
                   "verified_by": _m(((verified.get(f["key"]) or {}).get("by") or {}).get("name") or "") or None}
                  for f in app.get("extracted_facts", [])],
        "external": [{"field": _m(x["description"]), "value": _m(x["display"]), "source": _m(x["source"])}
                     for x in app.get("external_data_display", [])],
        # None: submitted before transactions were saved; [] : no bank statement in this application.
        "statements": _statements(app) if "statements" in app else None,
        "history": _history(app),
        "eligibility": {
            "explanation": _m(e.get("explanation") or ""),
            "rules": [{"rule_id": r["rule_id"], "text": _m(r["text"]), "value": _m(r["value_display"]),
                       "limit": _m(((r.get("operator") or "") + " " + r["limit_display"]).strip()),
                       "status": r["status"], "waivable_fail": bool(r["waivable"] and r["status"] == "Fail"),
                       # Inputs a check could not run without (traced through formulas when saved with them).
                       "needs": [_m(k) for k in (r.get("inputs_needed") or r.get("inputs_missing") or [])]
                       if r["status"] == "Unknown" else [],
                       # Passed because the underwriter allowed it (the value it lacks was not filled in).
                       "allowed": {"by": _m((a.get("by") or {}).get("name") or ""), "at": _utc(a.get("at")),
                                   "note": _m(a.get("note") or ""), "status_engine": r.get("status_engine")}
                       if (a := r.get("allowed_by")) else None,
                       "citation": cite(r.get("citation"))} for r in results],
            "face_match": face,
        },
        # Not shown in the report: the open items the analytics chat and the decisions work from (services/review.py).
        "attention": attention,
        "reverts": _reverts(app),
        "decision": _decision(app.get("decision")),
        "note": list(PRELIMINARY),
    }


def guide_steps(app: dict[str, Any]) -> list[dict[str, Any]]:
    """The analysis guide's open findings saved with the application (steps that are not Pass), or []."""
    return (app.get("guide_findings") or {}).get("items") or []


def _face(e: dict[str, Any]) -> dict[str, Any] | None:
    """The identity-vs-PAN face match (None when the policy has no photo check or it was never run)."""
    f = e.get("face_match") or next((r["face_match"] for r in e.get("results", []) if r.get("face_match")), None)
    if not f:
        return None

    def side(s: dict[str, Any] | None) -> dict[str, Any]:
        s = s or {}
        return {"document": _m(s.get("document") or ""), "file_name": _m(s.get("file_name") or ""),
                "page": s.get("page"), "detection_score": s.get("detection_score")}

    compared = f.get("status") == "compared" and isinstance(f.get("confidence"), (int, float))
    return {"compared": compared, "confidence": f.get("confidence") if compared else None,
            "confidence_display": _pct(f.get("confidence")) if compared else "-",
            "similarity": f.get("similarity") if compared else None,
            "identity": side(f.get("identity")), "pan": side(f.get("pan")),
            "method": _m(f.get("method") or ""), "note": _m(f.get("note") or "")}


def _reverts(app: dict[str, Any]) -> list[dict[str, Any]]:
    """Each revert, oldest first: the underwriter's remark, what was asked, what the Relationship Manager
    provided (typed, or read from which file and page), and eligibility before and after resubmission."""
    out = []
    for r in app.get("reverts") or []:
        d = r.get("decision") or {}
        values, docs = r.get("values") or {}, r.get("documents") or []
        items = []
        for q in r.get("requests") or []:
            if q.get("kind") == "document":
                names = [x["name"] for x in docs if q["id"] in x.get("request_ids", [])]
                value, source = ", ".join(names), "uploaded" if names else ""
            else:
                v = values.get(q["id"])
                value = (v or {}).get("display") or ""
                source = "" if not v else ("typed by the Relationship Manager" if v.get("source") == "message" else
                                           (v.get("file_name") or "document") + (f", page {v['page']}" if v.get("page")
                                                                                  else ""))
            items.append({"label": _m(q.get("label")), "kind": q.get("kind"), "value": _m(value), "source": _m(source),
                          "asked_because": _m(q.get("asked_because") or "")})
        changes = r.get("changes") or {}
        out.append({
            "n": r.get("n"), "resubmitted": r.get("status") == "resubmitted",
            "status": "Resubmitted" if r.get("status") == "resubmitted" else "Awaiting the Relationship Manager",
            "reason": _m(r.get("reason") or d.get("reason") or ""), "reverted_by": _m((d.get("by") or {}).get("name") or ""),
            "reverted_at": _utc(d.get("at")), "resubmitted_at": _utc(r.get("resubmitted_at")),
            "resubmitted_by": _m((r.get("resubmitted_by") or {}).get("name") or ""),
            # Files that answered a request (ones that matched nothing are kept on the record, not listed).
            "items": items, "files": [_m(x.get("name")) for x in docs if x.get("request_ids") or x.get("values")],
            "outcome_before": (r.get("eligibility_before") or {}).get("outcome"),
            "outcome_after": (r.get("eligibility_after") or {}).get("outcome"),
            "value_changes": [{"label": _m(c["label"]), "before": _m(c["before"]), "after": _m(c["after"])}
                              for c in changes.get("values", [])],
            "rule_changes": [{"rule_id": c["rule_id"], "text": _m(c["text"]), "before": c["before"], "after": c["after"]}
                             for c in changes.get("rules", [])],
        })
    return out


DECISION_LABEL = {"approve": "Approved", "revert": "Reverted to Relationship Manager", "reject": "Rejected"}


def _decision(d: dict[str, Any] | None) -> dict[str, Any] | None:
    """The underwriter's decision (None while the application awaits review)."""
    if not d:
        return None
    by = d.get("by") or {}
    return {"decision": d.get("decision"), "label": DECISION_LABEL.get(d.get("decision"), _m(d.get("status"))),
            "reason": _m(d.get("reason") or ""), "by": _m(by.get("name") or ""), "at": _utc(d.get("at"))}


def build_html(app: dict[str, Any]) -> str:
    v = view(app)

    def fact(k: str, val: str, border: str | None = None, span: int = 1) -> str:
        style = f"width:{25 * span}%" + (f"; border: 2.6pt solid {border}" if border else "")
        cols = f' colspan="{span}"' if span > 1 else ""
        return f'<td{cols} style="{style}"><span class="k">{_e(k)}</span><br/><span class="v">{val or "-"}</span></td>'

    files = f"{v['file_count']} · {v['submitted_by']}" if v["submitted_by"] else str(v["file_count"])
    outcome = v["outcome"] or "-"
    # Same order as the web view; the eligibility box has a thick border in a light shade of the outcome's colour.
    # Once approved or rejected, the decision takes that box's place (the outcome stays in the eligibility section).
    if v["status"] in DECIDED_BORDER:
        last = fact("Status", _e(v["status"]), DECIDED_BORDER[v["status"]], span=2)
    else:
        last = fact("Status", _e(v["status"])) + fact("Eligibility", _status(outcome), OUTCOME_BORDER.get(outcome, LINE))
    out = ['<table class="facts"><tr>' + fact("Application number", _e(v["number"]))
           + fact("Date", _when(v["submitted_at"])) + fact("Product", _e(v["product"]))
           + fact("Category", _e(v["category"])) + "</tr><tr>"
           + fact("Files · Submitted by" if v["submitted_by"] else "Files", _e(files))
           + fact("Applicant", _e(v["applicant_name"] or "-")) + last + "</tr></table>"]
    if d := v["decision"]:
        colour = DECISION_COLOUR.get(d["decision"], CHARCOAL)
        who = " · ".join(x for x in (d["by"] and f"by {d['by']}", _when(d["at"]) if d["at"] else "") if x)
        out.append(f'<div class="note" style="border-left-color:{colour}"><b style="color:{colour}">Underwriter '
                   f'decision: {_e(d["label"])}</b> <span class="small muted">{_e(who)}</span>'
                   + (f"<br/>{_e(d['reason'])}" if d["reason"] else "") + "</div>")

    out.append(_section(1, "Applicant details"))
    rows = [[_e(a["label"]), _e(a["value"]), _e(a["document"])] for a in v["applicant"]]
    out.append(_grid(["Detail", "Value", "Read from"], rows) if rows else "<p class='muted'>Not available.</p>")

    out.append(_section(2, "Collected details"))
    out.append(_grid(["Question", "Answer"], [[_e(d["question"]), _e(d["answer"])] for d in v["details"]]))

    out.append(_section(3, "Documents and assigned files"))
    out.append(_grid(["Document", "Required because", "Files"], [
        [f"<b>{_e(d['name'])}</b>", _e(d["reason"]), "<br/>".join(_e(f) for f in d["files"]) or "-"]
        for d in v["documents"]]))

    out.append(_section(4, "Extracted fields"))
    out.append(_grid(["Field", "Value", "Confidence", "Document", "Page"], [
        [_e(f["field"]), _e(f["value"]) + (" <span class='small muted'>(confirmed by applicant)</span>"
                                           if f["confirmed"] else "")
         + (" <span class='small muted'>(provided after revert)</span>" if f["after_revert"] else "")
         + (f" <span class='small muted'>(verified by underwriter {_e(f['verified_by'])})</span>"
            if f["verified_by"] else ""),
         _pct(f["confidence"]), _e(f["document"]), _e(f["page"] or "-")]
        for f in v["facts"]]))
    if v["external"]:
        out.append("<p style='margin-top:6pt'><b>External data</b></p>")
        out.append(_grid(["Field", "Value", "Source"], [[_e(x["field"]), _e(x["value"]), _e(x["source"])]
                                                         for x in v["external"]]))

    out.append(_section(5, "Bank statement transactions"))
    if v["statements"] is None:
        out.append("<p class='muted'>Not saved: this application was submitted before transactions were stored.</p>")
    elif not v["statements"]:
        out.append("<p class='muted'>No bank statement in this application.</p>")
    for s in v["statements"] or []:
        meta = " | ".join(x for x in (s["document"], s["pages"], s["period"],
                                      f"opening balance {s['opening']}" if s["opening"] else "",
                                      f"{len(s['rows'])} transactions") if x)
        out.append(f"<p style='margin-top:6pt'><b>{_e(s['file_name'])}</b> <span class='small muted'>{_e(meta)}"
                   "</span></p>")
        for p in s["problems"]:
            out.append(f"<p class='small' style='color:{STATUS_COLOUR['Refer']}'>{_e(p)}</p>")
        out.append(_grid(["Date", "Narration", "Debit", "Credit", "Balance"], [
            [_e(r["date"]), _e(r["narration"]) + (f"<br/><span class='small muted'>{_e(r['note'])}</span>"
                                                  if r["note"] else ""),
             _e(r["debit"]), _e(r["credit"]), _e(r["balance"])]
            for r in s["rows"]]))

    out.append(_section(6, "Eligibility"))
    if v["eligibility"]["explanation"]:
        out.append(f"<p>{_e(v['eligibility']['explanation'])}</p>")
    out.append(_grid(["Rule", "Applicant value", "Policy limit", "Status", "Citation"], [
        [f"<b>{_e(r['rule_id'])}</b> {_e(r['text'])}", _e(r["value"]), _e(r["limit"]), _status(r["status"])
         + ("<br/><span class='small muted'>waivable</span>" if r["waivable_fail"] else "")
         + (f"<br/><span class='small muted'>Needs {_e(', '.join(r['needs']))}</span>" if r["needs"] else "")
         + (f"<br/><span class='small' style='color:{STATUS_COLOUR['Refer']}'>Allowed by underwriter"
            f"{' (' + _e(r['allowed']['by']) + ')' if r['allowed']['by'] else ''}</span>"
            + (f"<br/><span class='small muted'>{_e(r['allowed']['note'])}</span>" if r["allowed"]["note"] else "")
            if r["allowed"] else ""),
         _cite(r["citation"])] for r in v["eligibility"]["rules"]]))
    if f := v["eligibility"]["face_match"]:
        out.append("<p style='margin-top:8pt'><b>Face match: identity document vs PAN card</b></p>")

        def where(s: dict[str, Any]) -> str:
            text = " | ".join(x for x in (s["file_name"], f"page {s['page']}" if s["page"] else "") if x)
            return (f"<b>{_e(s['document'] or '-')}</b><br/><span class='small muted'>{_e(text or 'no file')}</span>")

        confidence = (f"<b>{_e(f['confidence_display'])}</b><br/><span class='small muted'>No threshold: "
                      "underwriter review</span>" if f["compared"] else _status("Unknown")
                      + (f"<br/><span class='small muted'>{_e(f['note'])}</span>" if f["note"] else ""))
        out.append(_grid(["Identity document", "PAN card", "Match confidence"],
                         [[where(f["identity"]), where(f["pan"]), confidence]]))

    # The items needing attention are not printed: the underwriter gets them in the analytics chat
    # ("What needs to be checked?"), with why each is open and whether it can be waived.
    out.append(_section(7, "Reverts and responses"))
    if not v["reverts"]:
        out.append("<p class='muted'>None.</p>")
    for r in v["reverts"]:
        when = " · ".join(x for x in (r["reverted_by"] and f"by {_e(r['reverted_by'])}",
                                      _when(r["reverted_at"]) if r["reverted_at"] else "") if x)
        done = (f"Resubmitted{' by ' + _e(r['resubmitted_by']) if r['resubmitted_by'] else ''}"
                f"{', ' + _when(r['resubmitted_at']) if r['resubmitted_at'] else ''}" if r["resubmitted"] else _e(r["status"]))
        out.append(f"<p style='margin-top:6pt'><b>Revert {r['n']}</b> <span class='small muted'>{when} | {done}</span></p>"
                   f"<div class='note' style='margin-top:2pt; border-left-color:{STATUS_COLOUR['Refer']}'>"
                   f"<b>Underwriter's remark:</b> {_e(r['reason'] or '-')}</div>")
        out.append(_grid(["Requested", "Provided", "Source"], [
            [_e(i["label"]) + (" <span class='small muted'>(document)</span>" if i["kind"] == "document" else ""),
             f"<b>{_e(i['value'])}</b>" if i["value"] else "<span class='muted'>Not yet provided</span>",
             _e(i["source"] or "-")] for i in r["items"]]))
        if r["outcome_before"] or r["outcome_after"]:
            out.append(f"<p>Eligibility: {_status(r['outcome_before'] or '-')} before, "
                       f"{_status(r['outcome_after'] or '-')} after resubmission</p>")
        if r["value_changes"]:
            out.append(_grid(["Changed value", "Before", "After"],
                             [[_e(c["label"]), _e(c["before"]), _e(c["after"])] for c in r["value_changes"]]))
        if r["rule_changes"]:
            out.append(_grid(["Check", "Before", "After"],
                             [[f"<b>{_e(c['rule_id'])}</b> {_e(c['text'])}", _status(c["before"]), _status(c["after"])]
                              for c in r["rule_changes"]]))

    out.append(_section(8, "Application history"))
    out.append(_grid(["Date and time", "Event", "Status", "By"], [
        [_when(h["at"]), f"<b>{_e(h['event'])}</b>" + (f"<br/><span class='small muted'>{_e(h['note'])}</span>"
                                                       if h["note"] else ""),
         _e(h["status"]), _e(h["by"] or "-")] for h in v["history"]]))

    out.append(f'<div class="note small"><b>{_e(v["note"][0])}</b> {_e(v["note"][1])}</div>')
    return "".join(out)


def _rgb(hex_: str) -> tuple[float, float, float]:
    return tuple(int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


BANNER_H = 54


def _banner(page: pymupdf.Page, number: str) -> None:
    x0, y0, x1 = MARGIN, MARGIN, PAGE.width - MARGIN
    page.draw_rect(pymupdf.Rect(x0, y0, x1, y0 + BANNER_H), color=None, fill=_rgb(DEEP))
    page.draw_rect(pymupdf.Rect(x0 + 12, y0 + 11, x0 + 44, y0 + 43), color=None, fill=_rgb(PRIMARY))
    white = (1, 1, 1)
    page.insert_text((x0 + 17.5, y0 + 32), "CA", fontsize=14, fontname="hebo", color=white)
    page.insert_text((x0 + 54, y0 + 26), "Credit Assist", fontsize=15, fontname="hebo", color=white)
    page.insert_text((x0 + 54, y0 + 40), "Loan application report", fontsize=8.5, color=(0.85, 0.92, 0.97))
    label = "APPLICATION NO."
    page.insert_text((x1 - 12 - pymupdf.get_text_length(label, "helv", 7), y0 + 21), label, fontsize=7,
                     color=(0.85, 0.92, 0.97))
    page.insert_text((x1 - 12 - pymupdf.get_text_length(number, "hebo", 14), y0 + 39), number, fontsize=14,
                     fontname="hebo", color=white)


def render(app: dict[str, Any]) -> bytes:
    story = pymupdf.Story(html=f"<html><body>{build_html(app)}</body></html>", user_css=CSS)
    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    more, first = True, True
    while more:
        device = writer.begin_page(PAGE)
        more, _ = story.place(pymupdf.Rect(BODY.x0, MARGIN + BANNER_H + 8, BODY.x1, BODY.y1) if first else BODY)
        story.draw(device)
        writer.end_page()
        first = False
    writer.close()
    doc = pymupdf.open("pdf", buf.getvalue())
    _banner(doc[0], app["number"])
    doc.set_metadata({"title": f"Credit Assist - Application {app['number']}", "author": "Credit Assist",
                      "creator": "Credit Assist", "subject": f"{app['product']['name']} application report"})
    grey, blue = (0.42, 0.42, 0.42), _rgb(PRIMARY)
    w, h = PAGE.width, PAGE.height
    for i, page in enumerate(doc, 1):
        if i > 1:
            page.insert_text((MARGIN, 26), "Credit Assist", fontsize=8.5, fontname="hebo", color=blue)
            right = f"Application report  |  {app['number']}"
            page.insert_text((w - MARGIN - pymupdf.get_text_length(right, "helv", 7.5), 26), right, fontsize=7.5,
                             color=grey)
            page.draw_line((MARGIN, 32), (w - MARGIN, 32), color=blue, width=0.8)
        page.draw_line((MARGIN, h - 30), (w - MARGIN, h - 30), color=(0.81, 0.81, 0.81), width=0.5)
        page.insert_text((MARGIN, h - 19), "Preliminary result, subject to underwriter review", fontsize=6.8,
                         color=grey)
        num = f"Page {i} of {doc.page_count}"
        page.insert_text((w - MARGIN - pymupdf.get_text_length(num, "helv", 6.8), h - 19), num, fontsize=6.8,
                         color=grey)
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out

