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
from app.agents.qna.schemas import DecisionIntent, QnaResult, QnaToken, StandaloneQuestion
from app.config import settings
from app.rag import retriever, store
from app.rag.models import Citation, RetrievedChunk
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
                 f"applicant: {v['applicant_name']}", f"eligibility outcome: {v['outcome'] or 'not evaluated'}")]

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
                     "confirmed or corrected by the applicant" if f["confirmed"] else "")
        for f in v["facts"]])
    section("External data", [f"- {x['field']}: {x['value']} (source: {x['source']})" for x in v["external"]])
    metrics = {k: x for k, x in (e.get("metrics") or {}).items() if x is not None}
    section("Computed figures (deterministic rule engine)", [f"- {k}: {mask(display(k, x))}" for k, x in metrics.items()])
    section("Eligibility rule and check results", [
        "- " + _line(r["rule_id"], r["text"], f"value {r['value']}", f"limit {r['limit']}" if r["limit"] else "",
                     r["status"] + (" (waivable)" if r["waivable_fail"] else ""))
        for r in v["eligibility"]["rules"]])
    section("Items needing underwriter attention", [f"- {a['item']}: {a['status']} ({a['why']})" for a in v["attention"]])
    if v["eligibility"]["explanation"]:
        section("Eligibility explanation (AI-written at submission)", [v["eligibility"]["explanation"]])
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
    text = tools.CITE.sub("", text).strip()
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
