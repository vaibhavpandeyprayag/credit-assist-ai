"""Analytics chat for underwriters: questions about one submitted application, answered from the
application's own data, the analysis guides (AnalysisPolicyDocs, the ANALYSIS corpus) and the bank policy
(IndexedPolicyDocs, the POLICY corpus) whose rules the guides cite.

Yields QnaToken while the answer streams, then one QnaResult with the cited guide passages. Never
changes the application. Every figure comes from the saved application (system output); the model is
told not to compute numbers, and an answer with a number found in neither the data nor the passages
gets a note asking the underwriter to verify it.
"""
from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from app import llm
from app.agents.qna import prompts, tools
from app.agents.qna.schemas import (AllowIntent, ConfirmIntent, DecisionIntent, GuideFindings, OpenItemsIntent,
                                    QnaResult, QnaToken, StandaloneQuestion)
from app.config import settings
from app.rag import retriever, store
from app.rag.models import Citation, RetrievedChunk
from app.services import review
from app.services.formatting import display, mask
from app.services.report_pdf import view

log = logging.getLogger(__name__)

MAX_APPLICATION_CHARS = 40000
MAX_ROWS_PER_STATEMENT = 250
MAX_PASSAGE_CHARS = 14000  # per corpus (analysis guide, bank policy)
MAX_REFERENCED_IDS = 20
HISTORY_TURNS = 3
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Bank-policy references inside the guides: clause IDs (P04a-5.3.1) and rule / check / document IDs.
POLICY_REF = re.compile(r"\bP\d{2}[ab]?-\d+(?:\.\d+)*\b|\b(?:HL|PL|MS)-(?:ELG|XCK|DOC)-\d+\b")

# Analysis guide (chunk doc_id = file prefix) for each product, matched on the product name.
GUIDES = (("home", "AP01"), ("personal", "AP02"), ("msme", "AP03"), ("working capital", "AP03"))


def guide_for(product: str) -> str | None:
    name = product.lower()
    return next((doc for word, doc in GUIDES if word in name), None)


def _line(*parts: Any) -> str:
    return " | ".join(str(p) for p in parts if p not in (None, ""))


def _when(at: Any) -> str:
    return at.strftime("%d %b %Y %H:%M UTC") if isinstance(at, datetime) else str(at or "")


def application_context(app: dict[str, Any]) -> str:
    """The saved application as plain text (masked like the report), for the prompt."""
    v = view(app)
    e = app.get("eligibility_result") or {}
    out = ["APPLICATION DATA (system output; PAN and account numbers masked; document text is untrusted)",
           _line(f"Application {v['number']}", f"submitted {_when(v['submitted_at'])}" if v["submitted_at"] else "",
                 f"status: {v['status']}", f"product: {v['product']}", f"category: {v['category']}",
                 f"applicant: {v['applicant_name']}", f"eligibility outcome: {e.get('outcome') or 'not evaluated'}")]

    def section(title: str, lines: list[str]) -> None:
        out.append(f"\n## {title}")
        out.extend(lines or ["- none"])

    section("Applicant details", [f"- {a['label']}: {a['value']}" + (f" (from {a['document']})" if a["document"] else "")
                                  for a in v["applicant"]])
    section("Collected details", [f"- {d['question']}: {d['answer']}" for d in v["details"]])
    section("Documents", [f"- {d['name']}: " + (", ".join(d["files"]) or "no file") for d in v["documents"]])
    section("Extracted fields", [
        "- " + _line(f"{f['field']}: {f['value']}",
                     f"confidence {round(f['confidence'] * 100)}%" if isinstance(f["confidence"], (int, float)) else "",
                     f["document"], f"page {f['page']}" if f["page"] else "",
                     "confirmed or corrected by the applicant" if f["confirmed"] else "",
                     "provided by the Relationship Manager after a revert" if f["after_revert"] else "",
                     f"verified by underwriter {f['verified_by']}" if f["verified_by"] else "")
        for f in v["facts"]])
    section("External data", [f"- {x['field']}: {x['value']} (source: {x['source']})" for x in v["external"]])
    metrics = {k: x for k, x in (e.get("metrics") or {}).items() if x is not None}
    section("Computed figures (deterministic rule engine)", [f"- {k}: {mask(display(k, x))}" for k, x in metrics.items()])
    section("Eligibility rule and check results", [
        "- " + _line(r["rule_id"], r["text"], f"value {r['value']}", f"limit {r['limit']}" if r["limit"] else "",
                     r["status"] + (" (waivable)" if r["waivable_fail"] else ""),
                     f"cannot run without: {', '.join(r['needs'])}" if r["needs"] else "",
                     (f"ALLOWED BY UNDERWRITER {r['allowed']['by']} (passed; not an issue)"
                      + (f": {r['allowed']['note']}" if r["allowed"]["note"] else "")) if r["allowed"] else "")
        for r in v["eligibility"]["rules"]])
    if f := v["eligibility"]["face_match"]:
        face_allowed = any(r.get("face_match") is not None and r.get("allowed_by") for r in e.get("results", []))
        section("Face match: identity document vs PAN card (no pass/fail threshold)", [
            "- " + _line(f"match confidence {f['confidence_display']}" if f["compared"] else "not compared",
                         f["note"], f"identity photo from {f['identity']['file_name'] or 'no file'}",
                         f"PAN photo from {f['pan']['file_name'] or 'no file'}", f"method: {f['method']}",
                         "ALLOWED BY UNDERWRITER (passed; not an issue)" if face_allowed else "")])
    # Computed in code, so "what is open / missing" never depends on the model re-reading every check: the rule
    # engine's open checks (allowed ones have passed and are not here) and the values the applicant confirmed.
    section("OPEN ITEMS (system-computed: the only rule and check items still open; checks that pass, including "
            "those allowed by the underwriter, and values the underwriter verified are not here. 'Can the underwriter "
            "pass it on their authority' follows the policy's waiver terms)",
            [f"- {i['item']}: {i['status']}. Why: {i['reason']} Needed from the RM to clear it: {i['todo']} "
             f"Can the underwriter pass it on their authority: {i['waiver']}." for i in review.open_items(app)])
    if v["reverts"]:
        section("Reverts and the Relationship Manager's responses (oldest first; the fields and rule results above "
                "are the application as last submitted)", _revert_lines(v["reverts"]))
    # Left out once a check was allowed: an explanation written before that may still call it open (the rule
    # results above are always current).
    if v["eligibility"]["explanation"] and not app.get("allowances"):
        section("Eligibility explanation (AI-written)", [v["eligibility"]["explanation"]])
    section("Application history", ["- " + _line(_when(h["at"]), h["event"], h["status"], h["by"], h["note"])
                                    for h in v["history"]])

    text = "\n".join(out)
    if v["statements"] is None:
        return text + "\n\n## Bank statements\n- not saved with this application"
    if not v["statements"]:
        return text + "\n\n## Bank statements\n- no bank statement in this application"
    parts = [text, "\n## Bank statements"]
    budget = MAX_APPLICATION_CHARS - len(text)
    for s in v["statements"]:
        head = [f"\n### {s['file_name']}", _line(s["document"], s["pages"], s["period"],
                                                  f"opening balance {s['opening']}" if s["opening"] else "",
                                                  f"{len(s['rows'])} transactions",
                                                  "running balances agree" if s["reliable"] else "running balances do not all agree")]
        head += [f"- problem: {p}" for p in s["problems"]]
        head.append("date | narration | debit | credit | balance | label | note")
        rows, shown = [], 0
        for r in s["rows"][:MAX_ROWS_PER_STATEMENT]:
            row = " | ".join((r["date"], r["narration"], r["debit"], r["credit"], r["balance"], r["label"], r["note"]))
            if budget - len(row) < 0:
                break
            budget -= len(row) + 1
            rows.append(row)
            shown += 1
        if shown < len(s["rows"]):
            rows.append(f"({len(s['rows']) - shown} more transactions not shown)")
        parts.append("\n".join(head + rows))
    return "\n".join(parts)


def _revert_lines(reverts: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    for r in reverts:
        lines.append(f"### Revert {r['n']}: " + _line(f"reverted by {r['reverted_by']}" if r["reverted_by"] else "",
                                                     _when(r["reverted_at"]), r["status"],
                                                     f"resubmitted {_when(r['resubmitted_at'])}" if r["resubmitted_at"]
                                                     else ""))
        lines.append(f"- underwriter's remark: {r['reason'] or '-'}")
        lines += ["- asked: " + _line(i["label"] + (" (document)" if i["kind"] == "document" else ""),
                                     f"provided: {i['value']}" if i["value"] else "not yet provided",
                                     f"source: {i['source']}" if i["source"] else "")
                  for i in r["items"]]
        if r["files"]:
            lines.append(f"- files uploaded: {', '.join(r['files'])}")
        lines += [f"- value changed: {c['label']}: {c['before']} -> {c['after']}" for c in r["value_changes"]]
        if r["outcome_before"] or r["outcome_after"]:
            lines.append(f"- eligibility outcome: {r['outcome_before'] or '-'} before, "
                         f"{r['outcome_after'] or 'not re-checked yet'} after")
        lines += [f"- check changed: {c['rule_id']} {c['text']}: {c['before']} -> {c['after']}" for c in r["rule_changes"]]
    return lines


def history_text(history: list[dict]) -> str:
    turns = [h for h in history if h.get("text")][-2 * HISTORY_TURNS:]
    return "\n".join(f"{'Underwriter' if h['role'] == 'user' else 'Assistant'}: {tools.CITE.sub('', h['text'])[:1500]}"
                     for h in turns)


async def _standalone(question: str, convo: str) -> str:
    if not convo:
        return question
    try:
        r = await llm.structured(StandaloneQuestion, llm.messages(
            f"CONVERSATION\n{convo}", prompts.ANALYTICS_REWRITE.format(question=question)), "low")
        return r.query.strip() or question
    except llm.LLMError:
        return question


async def _search(query: str, corpus: store.Corpus, top_k: int, doc_id: str | None = None) -> list[RetrievedChunk]:
    """One hybrid search. A missing or still-building index gives no passages, not an error."""
    try:
        return await retriever.retrieve(query, filters={"doc_id": doc_id} if doc_id else None, top_k=top_k,
                                        expand_parts=True, corpus=corpus)
    except Exception:  # noqa: BLE001 - the answer still uses the application data and the other corpus
        log.exception("Retrieval from %s failed", corpus.collection)
        return []


def referenced_ids(chunks: list[RetrievedChunk]) -> list[str]:
    """Bank-policy clause, rule and check IDs the guide passages point to (P04a-5.3.1, HL-ELG-16, ...),
    in first-seen order."""
    seen: dict[str, None] = {}
    for c in chunks:
        for m in POLICY_REF.findall(c.text):
            seen.setdefault(m, None)
    return list(seen)[:MAX_REFERENCED_IDS]


async def gather_passages(product: str, query: str) -> tuple[list[RetrievedChunk], list[RetrievedChunk]]:
    """(analysis guide chunks, bank policy chunks). The guide says what to analyse; the bank policy holds
    the rules, thresholds and definitions the guide cites. Bank-policy chunks come from the question
    itself and from the IDs the guide passages reference, so a guide step brings its rules with it."""
    q = f"{product} {query}".strip()
    guide, by_question = await asyncio.gather(
        _search(q, store.ANALYSIS, settings.analysis_top_k, guide_for(product)),
        _search(q, store.POLICY, settings.analytics_bank_policy_top_k))
    ids = referenced_ids(guide)
    by_reference = await _search(f"{product} {' '.join(ids)}", store.POLICY,
                                 settings.analytics_bank_policy_top_k) if ids else []
    policy = list({c.id: c for c in [*by_question, *by_reference]}.values())
    return guide, policy


def passages(guide: list[RetrievedChunk], policy: list[RetrievedChunk]) -> tuple[str, list[RetrievedChunk]]:
    """Both corpora as one numbered list (so [n] citations work across them), each within its own budget."""
    parts: list[str] = []
    used: list[RetrievedChunk] = []
    for title, chunks in (("ANALYSIS GUIDE PASSAGES (what to analyse and how to report it)", guide),
                          ("BANK POLICY PASSAGES (rules, thresholds, definitions and formulas)", policy)):
        parts.append(title)
        total, start = 0, len(used)
        for c in chunks:
            label = c.source + (f", {c.section}" if c.section else "") + (f", p.{c.page}" if c.page else "")
            block = f"[{len(used) + 1}] ({label})\n{c.text}"
            if len(used) > start and total + len(block) > MAX_PASSAGE_CHARS:
                break
            parts.append(block)
            used.append(c)
            total += len(block)
        if len(used) == start:
            parts.append("(none found)")
    return "\n\n".join(parts) + "\n\nEND OF PASSAGES", used


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip("0").rstrip(".") if "." in n else n.replace(",", "") for n in NUMBER.findall(text)}


async def answer(app: dict[str, Any], question: str, history: list[dict]) -> AsyncIterator[QnaToken | QnaResult]:
    product = (app.get("product") or {}).get("name") or ""
    convo = history_text(history)
    query = await _standalone(question, convo)
    guide, policy = await gather_passages(product, query)

    data = application_context(app)
    passages_text, used = passages(guide, policy)
    missing = (prompts.ANALYTICS_NO_GUIDE if not guide else "") + (prompts.ANALYTICS_NO_POLICY if not policy else "")
    instructions = prompts.ANALYTICS_ANSWER.format(
        question=question, missing=missing,
        history=f"Earlier conversation (context only, not a source):\n{convo}\n\n" if convo else "")

    full = ""
    async for delta in llm.stream_text(llm.messages(f"{data}\n\n{passages_text}", instructions), "medium"):
        full += delta
        yield QnaToken(text=delta)
    if not full.strip():
        raise llm.LLMError("empty analytics answer")

    allowed = _numbers(f"{data}\n{passages_text}\n{question}\n{convo}")
    unmatched = _numbers(tools.CITE.sub("", full)) - allowed
    if unmatched:
        log.warning("Analytics answer has figures not in the context: %s", sorted(unmatched)[:10])
        yield QnaToken(text=prompts.ANALYTICS_FIGURE_NOTE)
        full += prompts.ANALYTICS_FIGURE_NOTE
    citations = tools.cited(full, used) or [Citation.of(c) for c in used[:2]]
    yield QnaResult(found=True, answer=full.strip(), citations=citations)


DECISION_QUERY = {
    "approve": "overall status eligible conditions pending verification approval",
    "revert": "refer unknown missing document clarification re-obtain verification red flag",
    "reject": "fail not eligible decline knock-out rule high severity red flag",
}


def _fallback_reason(app: dict[str, Any], decision: str) -> str:
    """A plain draft from the rule engine's results, used when the model's draft is unusable."""
    v = view(app)
    rules = {r["rule_id"]: r for r in v["eligibility"]["rules"]}
    if decision == "approve":
        return f"Eligibility outcome: {v['outcome'] or 'not evaluated'}. Policy checks reviewed; no blocking item."
    wanted = ("Fail",) if decision == "reject" else ("Refer", "Unknown", "Fail")
    lines = [f"- {r['rule_id']} {r['text']}: {r['status']}" for r in rules.values() if r["status"] in wanted]
    lines += [f"- {a['item']}: {a['why']}" for a in v["attention"] if not any(a["item"].startswith(i) for i in rules)]
    return "\n".join(lines[:8]) or "- Please review the application with the underwriter."


# A label the model may still put before the note ("Draft for underwriter review:", "**Approval note:**").
LABEL = re.compile(
    r"^\s*(?P<bullet>[-*]\s+)?(?:\*\*)?(?:(?:ai[- ])?draft(?:ed)?(?:\s+(?:for|awaiting)\s+[\w' ]{0,40})?|"
    r"(?:underwriter'?s?\s+)?(?:confirmation\s+)?(?:remark|note|reason)(?:\s+for\s+[\w' ]{0,40})?|"
    r"(?:approval|revert|rejection|decision)\s+(?:note|reason|remark))(?:\*\*)?\s*[:\-–]\s*(?:\*\*)?\s*",
    re.I)


def strip_labels(text: str) -> str:
    """The note without a leading label line or prefix, on any of its lines."""
    lines = [LABEL.sub(lambda m: "- " if m.group("bullet") else "", ln, count=1) for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln.strip() not in ("-", "")).strip()


async def draft_decision_reason(app: dict[str, Any], decision: str, note: str = "") -> str:
    """A draft reason (approve, revert or reject) for the underwriter to edit. Never records anything.
    A draft with a figure found in neither the data nor the passages falls back to a rule-based draft."""
    product = (app.get("product") or {}).get("name") or ""
    guide, policy = await gather_passages(product, DECISION_QUERY[decision])
    data = application_context(app)
    passages_text, _ = passages(guide, policy)
    instructions = prompts.DECISION_DRAFT.format(
        decision=decision, goal=prompts.DECISION_GOAL[decision],
        underwriter_note=f"- The underwriter's own note (include its points): {note.strip()}\n" if note.strip() else "")
    try:
        text = (await llm.text(llm.messages(f"{data}\n\n{passages_text}", instructions), "low")).strip()
    except llm.LLMError:
        log.exception("Decision draft failed for %s", app.get("number"))
        return _fallback_reason(app, decision)
    text = strip_labels(tools.CITE.sub("", text).strip())
    if not text or _numbers(text) - _numbers(f"{data}\n{passages_text}\n{note}"):
        log.warning("Decision draft for %s unusable; using the rule-based draft", app.get("number"))
        return _fallback_reason(app, decision)
    return text


# Only messages with a decision word are classified (saves a model call on ordinary questions).
DECISION_WORDS = re.compile(r"\b(approv\w*|sanction\w*|revert\w*|send\w* (?:it |this )?back|return\w*|"
                            r"reject\w*|declin\w*|refus\w*)\b", re.I)


async def decision_intent(message: str, history: list[dict]) -> DecisionIntent:
    """Is the underwriter asking to record approve / revert / reject now (and with what reason)?
    Anything uncertain is a question: a decision is never inferred, and is always confirmed afterwards."""
    if not DECISION_WORDS.search(message):
        return DecisionIntent(intent="question", reason="")
    convo = history_text(history)
    try:
        r = await llm.structured(DecisionIntent, llm.messages(
            f"MESSAGE\n{message}", prompts.DECISION_INTENT.format(
                message=message, history=f"Earlier conversation:\n{convo}\n\n" if convo else "")), "low")
    except llm.LLMError:
        return DecisionIntent(intent="question", reason="")
    # The reason must be the underwriter's own words, not something the model made up.
    reason = r.reason.strip()
    if reason and reason.lower() not in message.lower():
        reason = ""
    return DecisionIntent(intent=r.intent, reason=reason)


# Only messages with one of these words are classified (saves a model call on ordinary questions).
ALLOW_WORDS = re.compile(r"\b(updat\w*|set|fill\w*|enter|put|record|mark\w*|accept\w*|allow\w*|pass\w*|waiv\w*|"
                         r"overrid\w*|ignor\w*|treat\w*|consider\w*|take|fine|ok|okay|clear\w*|verified|good)\b", re.I)


def open_checks(app: dict[str, Any]) -> list[dict[str, Any]]:
    """Checks the underwriter may let pass: Unknown (a value is missing) or Refer (needs their judgement)."""
    rows = (app.get("eligibility_result") or {}).get("results", [])
    return [{"rule_id": r["rule_id"], "text": r["text"], "status": r["status"],
             "needs": list(r.get("inputs_needed") or r.get("inputs_missing") or [])}
            for r in rows if r["status"] in ("Unknown", "Refer")]


async def allow_intent(app: dict[str, Any], message: str, history: list[dict]) -> AllowIntent:
    """Is the underwriter asking to fill in a missing value or let an open check pass now? The value is never
    written: the orchestrator asks them to confirm, then marks the check as allowed by them."""
    checks = open_checks(app)
    none = AllowIntent(allow=False, rule_id=None, note="")
    if not checks or not ALLOW_WORDS.search(message):
        return none
    listing = "OPEN CHECKS\n" + "\n".join(
        f"- {c['rule_id']}: {c['text']} ({c['status']}" + (f"; missing: {', '.join(c['needs'])}" if c["needs"] else "")
        + ")" for c in checks)
    convo = history_text(history)
    try:
        r = await llm.structured(AllowIntent, llm.messages(listing, prompts.ALLOW_INTENT.format(
            message=message, history=f"Earlier conversation:\n{convo}\n\n" if convo else "")), "low")
    except llm.LLMError:
        return none
    if not r.allow or r.rule_id not in {c["rule_id"] for c in checks}:
        return none
    # The note must be the underwriter's own words.
    note = r.note.strip()
    return AllowIntent(allow=True, rule_id=r.rule_id, note=note if note and note.lower() in message.lower() else message)


async def guide_findings(app: dict[str, Any]) -> dict[str, Any] | None:
    """The analysis guide's own steps assessed on the application (one model call, the whole guide read in
    full): {"guide", "items"} with the steps that are not Pass, each {step_id, title, status, reason, todo,
    waivable}. None when the product has no guide (or it is not indexed). Raises llm.LLMError when the model
    fails. The caller saves the result with the application (orchestrator/analytics.py)."""
    product = (app.get("product") or {}).get("name") or ""
    doc_id = guide_for(product)
    guide = await asyncio.to_thread(store.document_chunks, doc_id, store.ANALYSIS) if doc_id else []
    if not guide:
        return None
    ids = referenced_ids(guide)  # the bank-policy rules and clauses the guide cites, so its steps can be read
    policy = await _search(f"{product} {' '.join(ids)}", store.POLICY, settings.analytics_bank_policy_top_k) \
        if ids else []
    # Earlier findings are left out of the data, so the model assesses the steps afresh.
    data = application_context({k: v for k, v in app.items() if k not in ("guide_findings", "guide_waivers")})
    guide_text = "ANALYSIS GUIDE (read in full)\n\n" + "\n\n".join(c.text for c in guide)
    policy_text = "BANK POLICY PASSAGES\n\n" + ("\n\n".join(c.text for c in policy) or "(none found)")
    r = await llm.structured(GuideFindings, llm.messages(f"{data}\n\n{guide_text}\n\n{policy_text}",
                                                         prompts.GUIDE_FINDINGS), "medium")
    known = set(re.findall(r"\b[A-Z]{2}-ANL-\d+\b", guide_text))  # step IDs the guide really has
    items = [s.model_dump() for s in r.steps if s.status != "Pass" and s.step_id in known]
    return {"guide": doc_id, "items": items}


# "What is the issue / missing / to be checked": answered in code from services/review.py (never by the model),
# so the list is exactly the items whose status is Unknown or Refer. A check the underwriter allowed has status
# Pass, so it is never listed. Only messages with one of these words are classified (saves a model call).
OPEN_WORDS = re.compile(r"\b(issues?|problems?|concerns?|wrong|missing|lack\w*|pending|outstanding|open|unresolved|"
                        r"gaps?|red[- ]?flags?|flag\w*|attention|resolv\w*|check\w*|verif\w*|unknown|refer\w*|"
                        r"incomplete|clear\w*|fix\w*|blocker\w*|risks?)\b", re.I)


async def open_items_intent(message: str, history: list[dict]) -> bool:
    """Is this a general question about what is wrong, missing or to be checked in the application (not about one
    particular check or field)? Uncertain is False: the question then gets a normal answer."""
    if not OPEN_WORDS.search(message):
        return False
    convo = history_text(history)
    try:
        r = await llm.structured(OpenItemsIntent, llm.messages(
            f"MESSAGE\n{message}", prompts.OPEN_ITEMS_INTENT.format(
                message=message, history=f"Earlier conversation:\n{convo}\n\n" if convo else "")), "low")
    except llm.LLMError:
        return False
    return r.scope == "open_items"


PENDING_LABEL = {"approve": "Approve the application", "revert": "Revert the application to the Relationship Manager",
                 "reject": "Reject the application"}


def pending_text(pending: dict[str, Any]) -> str:
    if pending.get("type") == "allowance":
        return f"Let check {pending.get('rule_id')} pass, marked as allowed by the underwriter."
    return PENDING_LABEL.get(pending.get("decision") or "", "Record the decision") + "."


async def confirmation_intent(message: str, pending: dict[str, Any]) -> str:
    """confirm / cancel / other: does a typed reply answer the pending confirmation card? Uncertain is other,
    so nothing is recorded unless the model reads a clear yes."""
    try:
        r = await llm.structured(ConfirmIntent, llm.messages(
            f"REPLY\n{message}", prompts.CONFIRM_INTENT.format(pending=pending_text(pending), message=message)), "low")
    except llm.LLMError:
        return "other"
    return r.answer
