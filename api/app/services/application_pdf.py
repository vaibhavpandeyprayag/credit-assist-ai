"""The application summary PDF, built from the application_lifecycle record.

Mirrors what the RM saw on screen: inputs, documents checklist, every extracted field with its
confidence, page, source snippet and review comments, and the full eligibility report (decision,
figures, each check's reason, sources and policy clauses). Laid out with PyMuPDF's HTML Story (already installed for PDF reading).

Every value is HTML-escaped: extracted text comes from uploaded documents and is untrusted.
"""
import html
import io
from datetime import datetime, timezone
from typing import Any

import pymupdf

PAGE = pymupdf.paper_rect("a4")
MARGIN = 34  # pt
TOP = 46  # room for the running header on pages 2+
BODY = pymupdf.Rect(MARGIN, TOP, PAGE.width - MARGIN, PAGE.height - 40)

# Theme (theme_primary_colors.md)
PRIMARY, DEEP, CHARCOAL, LINE, SURFACE = "#1E8BC3", "#0C6B9B", "#3B3B3B", "#CFCFCF", "#EFEFEF"
PILL = {  # background, text
    "pass": ("#D1FAE5", "#065F46"), "eligible": ("#D1FAE5", "#065F46"), "extracted": ("#D1FAE5", "#065F46"),
    "refer": ("#FEF3C7", "#92400E"), "needs_review": ("#FEF3C7", "#92400E"), "missing": ("#FEF3C7", "#92400E"),
    "fail": ("#FEE2E2", "#991B1B"), "not_eligible": ("#FEE2E2", "#991B1B"), "error": ("#FEE2E2", "#991B1B"),
    "skipped": (SURFACE, "#555555"), "not_configured": (SURFACE, "#555555"),
}
LABEL = {"pass": "Pass", "refer": "Refer", "fail": "Fail", "eligible": "Eligible", "not_eligible": "Not eligible",
         "extracted": "Extracted", "needs_review": "Needs review", "missing": "Missing", "skipped": "Skipped",
         "not_configured": "Not configured", "error": "Error"}
AMBER, RED, GREEN = "#92400E", "#991B1B", "#065F46"
NOT_IN_POLICY = "Not found in policy"

# Characters the built-in PDF fonts may not have.
PLAIN = str.maketrans({"\u2026": "...", "\u2013": "-", "\u2014": "-", "\u201c": '"', "\u201d": '"', "\u2018": "'",
                       "\u2019": "'", "\u20b9": "INR ", "\u2713": "Yes", "\u2717": "No", "\u2192": "->",
                       "\u00b7": "|", "\u00a0": " ", "\u00d7": "x"})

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
h3 {{ font-size: 9.2pt; margin: 9pt 0 3pt 0; color: {CHARCOAL}; }}
.muted {{ color: #6B6B6B; }}
.small {{ font-size: 7.2pt; }}
.num {{ text-align: right; }}
.quote {{ font-style: italic; color: #555555; }}
.flag {{ color: {AMBER}; font-weight: bold; font-size: 7.4pt; }}
.card td {{ border: 0.6px solid {LINE}; padding: 4pt 5pt; vertical-align: top; }}
.decision td {{ padding: 6pt 8pt; vertical-align: middle; }}
.note {{ border: 0.6px solid {LINE}; border-left: 2.5pt solid {LINE}; padding: 5pt; }}
"""


# ---------- formatting ----------
def _e(v: Any) -> str:
    return html.escape(str(v).translate(PLAIN))


def _num(n: float) -> str:
    """Indian digit grouping: 4000000 -> 40,00,000."""
    whole, frac = f"{abs(n):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    text = ",".join(groups + [tail]) if groups else tail
    return ("-" if n < 0 else "") + text + ("" if frac == "00" else f".{frac}")


def _scalar(v: Any) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, (int, float)):
        return _num(float(v))
    return _e(v)


def _when(v: Any) -> str:
    if isinstance(v, datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        return v.strftime("%d %b %Y, %H:%M UTC")
    return _e(v or "")


def _pill(status: str, text: str | None = None, cell: bool = False) -> str:  # noqa: ARG001 (cell kept for callers)
    """A status label as bold text in its colour. No background: MuPDF's HTML layout draws
    backgrounds out of place when a table cell wraps, leaving stray colour bars."""
    fg = PILL.get(status, (SURFACE, "#555555"))[1]
    return f'<b style="color:{fg}">{_e(text or LABEL.get(status, status))}</b>'


def _grid(head: list[str], rows: list[list[str]], _widths: list[int] | None = None, nums: tuple[int, ...] = ()) -> str:
    """`rows` hold ready (escaped) HTML. Columns size to their content (MuPDF ignores set widths)."""
    th = "".join(f"<th>{_e(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f'<td class="{"num" if i in nums else ""}">{c}</td>' for i, c in enumerate(r))
                   + "</tr>" for r in rows)
    return f'<table class="grid"><tr>{th}</tr>{body}</table>'


def _section(n: int, title: str) -> str:
    return f'<table class="sec"><tr><td>{n}. {_e(title)}</td></tr></table>'


def _rows(v: Any) -> list[dict[str, Any]] | None:
    """Rows of a multi-column array value (transactions, earnings components), else None."""
    if not isinstance(v, list):
        return None
    rows = [r for r in v if isinstance(r, dict)]
    return rows if rows and len(rows[0]) > 1 else None


def _rows_table(label: str, rows: list[dict[str, Any]]) -> str:
    """Every row, in its own table under the field list."""
    keys = list(rows[0])
    nums = tuple(i for i, k in enumerate(keys)
                 if any(isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool) for r in rows))
    return (f"<p style='margin-top:4pt'><b>{_e(label)}</b> <span class='muted small'>| {len(rows)} rows</span></p>"
            + _grid([k.replace("_", " ").capitalize() for k in keys], [[_scalar(r.get(k)) for k in keys] for r in rows],
                    nums=nums))


def _value(v: Any) -> str:
    """A field value as text; multi-column arrays are shown as their own table (see _rows_table)."""
    if isinstance(v, list):
        if rows := _rows(v):
            return f"<span class='muted'>{len(rows)} rows, listed below</span>"
        items = [next(iter(x.values()), "") if isinstance(x, dict) else x for x in v]
        return ", ".join(_scalar(x) for x in items)
    if isinstance(v, dict):
        return "<br/>".join(f"{_e(k)}: {_scalar(x)}" for k, x in v.items())
    return _scalar(v)


def _size(n: int) -> str:
    return f"{n} B" if n < 1024 else f"{round(n / 1024)} KB" if n < 1024 * 1024 else f"{n / 1048576:.1f} MB"


def _input(rec: dict[str, Any], key: str) -> str:
    return next((i.get("display") or "" for i in rec.get("inputs", []) if i["key"] == key), "")


# ---------- page 1 header ----------
def _cover(rec: dict[str, Any]) -> str:
    e = rec.get("eligibility") or {}
    decision = e.get("decision", "")
    by = rec.get("created_by") or {}
    # The brand banner itself is drawn onto page 1 in render_application_pdf (see _banner).
    def fact(k: str, v: str) -> str:
        return f'<td style="width:25%"><span class="k">{_e(k)}</span><br/><span class="v">{v or "-"}</span></td>'

    facts = (
        '<table class="facts"><tr>'
        + fact("Applicant", _e(_input(rec, "applicant_name"))) + fact("Phone", _e(_input(rec, "applicant_phone")))
        + fact("Product", _e(rec["product"]["name"])) + fact("Loan amount", _e(_input(rec, "loan_amount")))
        + "</tr><tr>"
        + fact("Tenure", _e(_input(rec, "loan_tenure_years"))) + fact("Submitted", _when(rec.get("created_at")))
        + fact("Submitted by", f"{_e(by.get('name', ''))} ({_e(by.get('role', ''))})")
        + f'<td><span class="k">Eligibility</span><br/>{_pill(decision)}</td>'
        + "</tr></table>"
    )
    return facts


# ---------- sections ----------
def _inputs(rec: dict[str, Any]) -> str:
    rows, group = [], None
    for f in rec.get("inputs", []):
        rows.append([f"<b>{_e(f['group'])}</b>" if f["group"] != group else "", _e(f["label"]),
                     _e(f.get("display") or "") or '<span class="muted">Not given</span>'])
        group = f["group"]
    return _section(1, "Application inputs") + _grid(["Section", "Field", "Value"], rows, [22, 33, 45])


def _checklist(rec: dict[str, Any]) -> str:
    rows = []
    docs = rec.get("documents", [])
    for d in docs:
        files = "<br/>".join(f"{_e(f['name'])} <span class='muted small'>({_size(f.get('size', 0))})</span>"
                             for f in d.get("files", [])) or (_e(d["value"]) if d.get("value") else "")
        result = d.get("extraction") or {}
        rows.append([
            f"<b>{_e(d['label'])}</b><br/><span class='small muted'>{_e(d['group'])}</span>",
            "Required" if d["required"] else '<span class="muted">Optional</span>',
            _pill("extracted", "Provided", cell=True) if d["provided"] else _pill("skipped", "Not provided", cell=True),
            files or '<span class="muted">-</span>',
            _pill(result["status"], cell=True) if result.get("status") else '<span class="muted">-</span>',
        ])
    provided = sum(d["provided"] for d in docs)
    required = [d for d in docs if d["required"]]
    return (_section(2, "Documents checklist")
            + f"<p class='muted'>{provided} of {len(docs)} documents provided; "
              f"{sum(d['provided'] for d in required)} of {len(required)} required.</p>"
            + _grid(["Document", "Required", "Status", "Files / value", "Extraction"], rows, [30, 11, 14, 31, 14]))


def _extracted(rec: dict[str, Any]) -> str:
    out = [_section(3, "Information extracted"),
           "<p class='muted small'>Read by the Document Agent. Confidence below the field's threshold, and every "
           "review comment, is shown as on screen.</p>"]
    for d in rec.get("documents", []):
        r = d.get("extraction")
        if not r:
            continue
        head = [f"<b style='font-size:9.5pt'>{_e(d['label'])}</b>", _pill(r.get("status", ""))]
        if r.get("message"):
            head.append(f"<span class='small'>{_e(r['message'])}</span>")
        if (r.get("attempt") or 1) > 1:
            head.append("<span class='small muted'>Re-checked with OCR</span>")
        out.append(f"<p style='margin-top:9pt'>{'  '.join(head)}</p>")
        if not r.get("files"):
            continue
        for f in r["files"]:
            meta = [f"{f.get('pages', 0)} page{'' if f.get('pages') == 1 else 's'}"]
            if f.get("ocr_pages"):
                meta.append(f"OCR on page {', '.join(map(str, f['ocr_pages']))}")
            if f.get("image_pages"):
                meta.append(f"images on page {', '.join(map(str, f['image_pages']))}")
            out.append(f"<p style='margin-top:4pt'><b>{_e(f['name'])}</b> <span class='muted small'>| {_e(' | '.join(meta))}</span></p>")
            if f.get("error"):
                out.append(f"<p style='color:{RED}'>{_e(f['error'])}</p>")
            if f.get("checks"):
                out.append(_grid(["Quality check", "Result", "Detail"], [
                    [_e(c["label"]), _pill("pass", "Passed", cell=True) if c["passed"] else _pill("fail", "Failed", cell=True),
                     _e(c["detail"])]
                    for c in f["checks"]], [30, 12, 58]))
            fields = [x for x in f.get("fields", []) if x.get("applicable", True)]
            if not fields:
                continue
            rows, row_tables = [], []
            for x in fields:
                v = x.get("value")
                if found_rows := _rows(v):
                    row_tables.append(_rows_table(x["label"], found_rows))
                found = v not in (None, "", [])
                cell = _value(v) if found else '<span class="muted"><i>Not found</i></span>'
                if found and x.get("snippet") and not isinstance(v, list):
                    cell += f"<br/><span class='quote small'>\"{_e(x['snippet'])}\"</span>"
                for flag in x.get("flags", []):
                    cell += f"<br/><span class='flag'>{_e(flag)}</span>"
                conf, need = x.get("confidence"), x.get("min_confidence", 0.8)
                conf_cell = ""
                if found and conf is not None:
                    low = conf < need
                    conf_cell = (f"<b style='color:{AMBER if low else GREEN}'>{round(conf * 100)}%</b>"
                                 + (f"<br/><span class='small muted'>needs {round(need * 100)}%</span>" if low else ""))
                rows.append([_e(x["label"]), cell, conf_cell, str(x["page"]) if found and x.get("page") is not None else ""])
            out.append(_grid(["Field", "Value, source text and comments", "Confidence", "Page"], rows))
            out += row_tables
    return "".join(out)


def _eligibility(rec: dict[str, Any]) -> str:
    e = rec.get("eligibility")
    if not e:
        return ""
    decision = e.get("decision", "")
    employment = {"salaried": "Salaried", "self_employed": "Self-employed"}.get(e.get("employment") or "", "Not identified")
    count = {s: sum(c["status"] == s for c in e["checks"]) for s in ("pass", "refer", "fail")}
    bg, fg = PILL.get(decision, (SURFACE, CHARCOAL))
    out = [
        _section(4, "Eligibility report"),
        f'<table class="decision" style="border:0.6px solid {LINE}"><tr>'
        f'<td style="width:72%"><b style="font-size:10pt">{_e(e.get("product_name", ""))} eligibility</b><br/>'
        f'<span class="muted small">Checked on {_e(e.get("checked_on", ""))} | Employment: {employment}</span><br/>'
        f'<span>{_e(e.get("summary", ""))}</span><br/>'
        f'<span class="small"><b style="color:{GREEN}">{count["pass"]} pass</b>  |  <b style="color:{AMBER}">{count["refer"]} refer</b>'
        f'  |  <b style="color:{RED}">{count["fail"]} fail</b></span></td>'
        f'<td style="width:28%;text-align:center;border:1.5px solid {fg};color:{fg};font-size:13pt;font-weight:bold">'
        f'{_e(LABEL.get(decision, decision))}</td></tr></table>',
    ]

    figures = e.get("figures") or []
    if figures:
        cells = [f'<td style="width:{100 // len(figures)}%"><span class="k">{_e(f["label"]).upper()}</span><br/>'
                 f'<span style="font-size:11pt;font-weight:bold">{_e(f["value"])}</span><br/>'
                 f'<span class="small muted">{_e(f["detail"])}</span></td>' for f in figures]
        out.append(f'<table class="card" style="margin-top:6pt"><tr>{"".join(cells)}</tr></table>')

    rows = []
    for c in e["checks"]:
        seen_src: set[tuple] = set()
        unique = [s for s in c.get("sources", [])  # as on screen: one entry per document, field and file
                  if (k := (s["document"], s["field"], s.get("file"))) not in seen_src and not seen_src.add(k)]
        sources = "; ".join(
            f"<span style='color:{AMBER}'>" * bool(s.get("needs_review"))
            + f"{_e(s['document'])} | {_e(s['field'])}" + (f" (p. {s['page']})" if s.get("page") is not None else "")
            + (" - needs review</span>" if s.get("needs_review") else "")
            for s in unique)
        criterion = (f"<b>{_e(c['label'])}</b><br/><span class='small'>{_e(c['detail'])}</span>"
                     + (f"<br/><span class='small muted'>From: {sources}</span>" if sources else ""))
        limit = (f"<b style='color:{AMBER}'>{NOT_IN_POLICY}</b>" if c["requirement"] == NOT_IN_POLICY
                 else _e(c["requirement"]))
        clauses = "<br/>".join(f"<b style='color:{DEEP}'>{_e(x.get('clause') or x.get('section') or x['chunk_id'])}</b>"
                               for x in c.get("citations", [])) or "-"
        rows.append([criterion, _e(c["applicant"]) if c.get("applicant") else '<span class="muted"><i>Not found</i></span>',
                     limit, _pill(c["status"], cell=True), clauses])
    out.append("<h3>Eligibility checklist</h3>"
               + _grid(["Criterion and reason", "Applicant", "Policy limit", "Status", "Policy clause"], rows,
                       [41, 14, 22, 9, 14]))

    seen, cites = set(), []
    for c in e["checks"]:
        for x in c.get("citations", []):
            key = (x["chunk_id"], x.get("clause"))
            if key in seen:
                continue
            seen.add(key)
            where = " | ".join(p for p in (x.get("section"), f"p. {x['page']}" if x.get("page") is not None else None) if p)
            cites.append([f"<b style='color:{DEEP}'>{_e(x.get('clause') or '-')}</b>",
                          f"{_e(x['source'])}<br/><span class='small muted'>{_e(where)}</span>",
                          f"<span class='quote'>\"{_e(x['quote'].replace('**', ''))}\"</span>"])
    if cites:
        out.append("<h3>Policy clauses cited (wording the limits were read from)</h3>"
                   + _grid(["Clause", "Policy document", "Policy wording"], cites, [11, 30, 59]))

    # "How the rules were fetched" and the Policy Agent steps are left out of the summary;
    # both stay in the application_lifecycle record and on the application page.
    out.append('<div class="note small" style="margin-top:8pt">Decision support only: limits are read from the policy '
               "passages, every figure is computed by the rule engine, and a credit officer must review the result "
               "before any sanction.</div>")
    return "".join(out)


# ---------- render ----------
BANNER_H = 54  # pt


def _rgb(hex_: str) -> tuple[float, float, float]:
    return tuple(int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def _banner(page: pymupdf.Page, application_no: str) -> None:
    """The Credit Assist brand banner across the top of page 1."""
    x0, y0, x1 = MARGIN, MARGIN, PAGE.width - MARGIN
    page.draw_rect(pymupdf.Rect(x0, y0, x1, y0 + BANNER_H), color=None, fill=_rgb(DEEP))
    page.draw_rect(pymupdf.Rect(x0 + 12, y0 + 11, x0 + 44, y0 + 43), color=None, fill=_rgb(PRIMARY))
    white = (1, 1, 1)
    page.insert_text((x0 + 17.5, y0 + 32), "CA", fontsize=14, fontname="hebo", color=white)
    page.insert_text((x0 + 54, y0 + 26), "Credit Assist AI", fontsize=15, fontname="hebo", color=white)
    page.insert_text((x0 + 54, y0 + 40), "Loan application summary", fontsize=8.5, color=(0.85, 0.92, 0.97))
    label = "APPLICATION NO."
    page.insert_text((x1 - 12 - pymupdf.get_text_length(label, "helv", 7), y0 + 21), label, fontsize=7, color=(0.85, 0.92, 0.97))
    page.insert_text((x1 - 12 - pymupdf.get_text_length(application_no, "hebo", 14), y0 + 39), application_no,
                     fontsize=14, fontname="hebo", color=white)


def render_application_pdf(rec: dict[str, Any]) -> bytes:
    body = _cover(rec) + _inputs(rec) + _checklist(rec) + _extracted(rec) + _eligibility(rec)
    story = pymupdf.Story(html=f"<html><body>{body}</body></html>", user_css=CSS)
    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    more, first = True, True
    while more:
        device = writer.begin_page(PAGE)
        # Page 1 starts below the brand banner; later pages below the running header.
        more, _ = story.place(pymupdf.Rect(BODY.x0, MARGIN + BANNER_H + 8, BODY.x1, BODY.y1) if first else BODY)
        story.draw(device)
        writer.end_page()
        first = False
    writer.close()

    doc = pymupdf.open("pdf", buf.getvalue())
    _banner(doc[0], rec["application_no"])
    doc.set_metadata({"title": f"Credit Assist AI - Application {rec['application_no']}", "author": "Credit Assist AI",
                      "creator": "Credit Assist AI", "subject": f"{rec['product']['name']} application summary"})
    generated = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    grey, blue = (0.42, 0.42, 0.42), (0.118, 0.545, 0.765)
    w, h = PAGE.width, PAGE.height
    for i, page in enumerate(doc, 1):
        if i > 1:  # running header
            page.insert_text((MARGIN, 26), "Credit Assist AI", fontsize=8.5, fontname="hebo", color=blue)
            right = f"Application summary  |  {rec['application_no']}"
            page.insert_text((w - MARGIN - pymupdf.get_text_length(right, "helv", 7.5), 26), right, fontsize=7.5, color=grey)
            page.draw_line((MARGIN, 32), (w - MARGIN, 32), color=blue, width=0.8)
        page.draw_line((MARGIN, h - 30), (w - MARGIN, h - 30), color=(0.81, 0.81, 0.81), width=0.5)
        page.insert_text((MARGIN, h - 19), f"Generated by Credit Assist AI on {generated}  |  Confidential - for internal credit use",
                         fontsize=6.8, color=grey)
        num = f"Page {i} of {doc.page_count}"
        page.insert_text((w - MARGIN - pymupdf.get_text_length(num, "helv", 6.8), h - 19), num, fontsize=6.8, color=grey)
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out
