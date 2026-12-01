"""Revert follower agent: after an underwriter reverts an application, work out what the Relationship
Manager must provide (from the underwriter's remark and the application), then read the RM's typed answers
and uploaded PDFs / images for those items.

The LLM only plans the requests and reads values; code validates every value (type, format, options), checks
that a value read from a document occurs on its page, and decides what is still missing. Never changes the
application: the orchestrator stores the answers and resubmits.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from app import llm
from app.agents.revert_follower import prompts, tools
from app.agents.revert_follower.schemas import DocumentReading, MessageAnswers, RevertPlan
from app.services import files
from app.services.pages import content_parts, ocr_text

log = logging.getLogger(__name__)

missing = tools.missing
show = tools.show
add_check_inputs = tools.complete_plan


def fallback_plan(catalog: dict[str, dict[str, Any]], reason: str) -> list[dict[str, Any]]:
    """One free-text request for what the remark asks (used when planning fails)."""
    return tools.clean_plan([], catalog, reason)


async def plan(application_text: str, reason: str, catalog: dict[str, dict[str, Any]],
               formulas: list[str] | None = None, unknown: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The requests for the RM: [{id, label, kind (value | document), type, key, allowed_values, asked_because}].
    `catalog` is the application's fields by key: {label, type, allowed_values, current, missing_input};
    `formulas` the computed figures ("ltv_pct = proposed_loan_inr / property_value_for_ltv_inr * 100")."""
    listing = "CATALOG (application fields; key: label, type, current value)\n" + "\n".join(
        f"- {k}: {c['label']} ({c['type']}" + (f"; options: {', '.join(c['allowed_values'])}" if c.get("allowed_values")
                                                 else "") + f"; current value: {c.get('current') or 'not provided'}"
        + ("; a rule needs it and nothing in the application provides it" if c.get("missing_input") else "") + ")"
        for k, c in catalog.items())
    if formulas:
        listing += "\n\nCOMPUTED FIGURES (computed by the rule engine from the keys above; never ask for these)\n" + \
            "\n".join(f"- {f}" for f in formulas)
    if unknown:
        listing += "\n\nUNKNOWN CHECKS (the rule engine could not run these; CATALOG keys each still needs)\n" + \
            "\n".join(f"- {u['rule_id']}: {u['text']}; needs: {', '.join(u['keys'])}" for u in unknown)
    r = await llm.structured(RevertPlan, llm.messages(f"{application_text}\n\n{listing}",
                                                      prompts.PLAN.format(reason=reason)), "medium")
    return tools.complete_plan(tools.clean_plan(r.items, catalog, reason, unknown), unknown or [], catalog)


def _take(requests: list[dict[str, Any]], answers: dict[str, Any], source: dict[str, Any]
          ) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Validated values by request id, and a message for each value that is not valid."""
    by_id = {r["id"]: r for r in requests if r["kind"] == "value"}
    values, problems = {}, []
    for rid, raw in answers.items():
        item = by_id.get(rid)
        if not item:
            continue
        ok, value, message = tools.validate(item, raw)
        if not ok:
            problems.append(message)
            continue
        values[rid] = {"value": value, "display": tools.show(item, value), "raw": str(raw)[:200], **source}
    return values, problems


async def read_message(message: str, requests: list[dict[str, Any]], values: dict[str, Any]
                       ) -> tuple[dict[str, dict[str, Any]], list[str], bool]:
    """(values found in the message, problems, asks to submit)."""
    if not any(r["kind"] == "value" for r in requests):
        return {}, [], False
    r = await llm.structured(MessageAnswers, llm.messages(tools.requests_text(requests, values),
                                                          prompts.READ_MESSAGE.format(message=message)), "low")
    answers = {a.id: a.value for a in r.answers if a.value.strip()}
    found, problems = _take(requests, answers, {"source": "message", "confidence": 1.0})
    return found, problems, r.submit


async def read_document(record: dict[str, Any], requests: list[dict[str, Any]], values: dict[str, Any]
                        ) -> tuple[dict[str, dict[str, Any]], list[str], list[str]]:
    """(values read from the file, ids of the requested documents it is, problems). A value whose source
    text is not on its page is not used."""
    pages = await asyncio.to_thread(files.pages, record)
    reading = await llm.structured(DocumentReading, llm.messages(
        [{"type": "text", "text": tools.requests_text(requests, values)}, *content_parts(record["name"], pages)],
        prompts.READ_DOCUMENT), "low")
    texts = {p.number: (p.text, True) if p.source == "text" else (await asyncio.to_thread(ocr_text, p), False)
             for p in pages}
    answers, where = {}, {}
    for v in reading.values:
        if not v.value or not str(v.value).strip():
            continue
        check = [v.source_page] if v.source_page in texts else list(texts)
        if not any(tools.snippet_found(v.source_snippet, *texts[p]) for p in check):
            log.info("Revert value %s from %s not used: source text not on the page", v.id, record["name"])
            continue
        answers[v.id] = v.value
        where[v.id] = {"page": v.source_page if v.source_page in texts else None,
                       "confidence": tools.clamp(v.confidence),
                       "snippet": (v.source_snippet or "")[:200]}
    found, problems = _take(requests, answers, {"source": "document", "file_id": record["_id"],
                                                "file_name": record["name"]})
    for rid in found:
        found[rid].update(where.get(rid, {}))
    doc_ids = {r["id"] for r in requests if r["kind"] == "document"}
    return found, [i for i in reading.document_items if i in doc_ids], problems
