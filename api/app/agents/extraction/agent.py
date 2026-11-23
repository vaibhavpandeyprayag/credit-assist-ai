"""Extraction agent: one LLM call per segment with a JSON Schema built from that document's FieldSpecs.

Only the fields listed for the document are extracted. A value whose source_snippet does not occur in
the page text is rejected. Bank statements: services/statement.py parses the rows in code, the LLM only
labels narrations the keywords leave ambiguous (in batches), and code computes every aggregate field.
Results are cached by file hash.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from app import llm
from app.agents.extraction import prompts, schemas, tools
from app.services import files, statement
from app.services.pages import PageContent, content_parts, ocr_text
from app.specs.models import DocumentSpec

log = logging.getLogger(__name__)
LABEL_BATCH = 40


async def extract(record: dict[str, Any], pages_wanted: list[int], doc: DocumentSpec) -> dict[str, dict[str, Any]]:
    """Facts by field key: {value, confidence, source_page, source_snippet, method, note, doc_id, file_id, file_name}.
    A bank statement also returns its parsed transactions under STATEMENT_KEY (see pop_statement)."""
    pages = await asyncio.to_thread(files.pages, record, pages_wanted)
    out: dict[str, dict[str, Any]] = {}
    llm_fields = [f for f in doc.fields if not f.aggregate]
    code_fields = [f for f in doc.fields if f.aggregate]
    jobs = []
    if llm_fields:
        jobs.append(_llm_fields(record, pages, doc, llm_fields))
    if code_fields:
        jobs.append(_statement_fields(record, [p.number for p in pages], doc, code_fields))
    for part in await asyncio.gather(*jobs):
        out.update(part)
    for fact in out.values():
        fact.update({"doc_id": doc.doc_id, "file_id": record["_id"], "file_name": record["name"]})
    return out


def pop_statement(facts: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """Take the parsed transactions out of an extract() result (None for documents without a table)."""
    return facts.pop(STATEMENT_KEY, None)


async def _llm_fields(record: dict[str, Any], pages: list[PageContent], doc: DocumentSpec,
                      fields: list[Any]) -> dict[str, dict[str, Any]]:
    schema = schemas.fields_schema(fields)
    instructions = prompts.extract(doc.name, doc.hint)
    parts = [[p.number for p in pages], instructions, schema]
    data = await asyncio.to_thread(files.cache_get, "extraction", record["sha256"], parts)
    if data is None:
        data = await llm.structured(schema, llm.messages(content_parts(record["name"], pages), instructions), "low",
                                    name="fields")
        await asyncio.to_thread(files.cache_put, "extraction", record["sha256"], parts, data)
    texts = {p.number: (p.text, True) if p.source == "text" else (await asyncio.to_thread(ocr_text, p), False)
             for p in pages}
    out = {}
    for f in fields:
        fact, rejected = tools.clean(f.key, data.get(f.key), texts)
        fact.update({"method": "llm", "note": f"Not used: {rejected}." if rejected else None})
        if rejected:
            log.info("Rejected %s from %s: %s", f.key, record["name"], rejected)
        out[f.key] = fact
    return out


STATEMENT_KEY = "__statement__"  # not a field: the parsed transactions, saved with the application


async def _statement_fields(record: dict[str, Any], page_numbers: list[int], doc: DocumentSpec,
                            fields: list[Any]) -> dict[str, dict[str, Any]]:
    data = await asyncio.to_thread(files.data, record)
    st = await asyncio.to_thread(statement.parse, data, record["kind"], page_numbers)
    labels = [lb.model_dump() for lb in doc.narration_labels]
    row_labels = statement.keyword_labels(st.rows, labels)
    if labels:
        row_labels = await _label_ambiguous(record, st.rows, row_labels, labels)
    confidence = 1.0 if st.reliable else 0.6
    note = None if st.reliable else ("Rows could not all be checked against the balances; please confirm."
                                     if st.rows else "No transaction table could be read.")
    last_page = st.rows[-1]["page"] if st.rows else None
    out = {}
    for f in fields:
        value = statement.aggregate(st, f.aggregate.model_dump(), row_labels)
        out[f.key] = {"value": value, "confidence": confidence if value is not None else None,
                      "source_page": last_page if value is not None else None,
                      "source_snippet": f"Computed from {len(st.rows)} transactions" if value is not None else None,
                      "method": "code", "note": note}
    # The rows every figure above was computed from (popped by the orchestrator, never treated as a field).
    out[STATEMENT_KEY] = {"pages": page_numbers, "opening": st.opening, "start": st.start, "end": st.end,
                          "reliable": st.reliable, "problems": st.problems,
                          "rows": [{**r, "label": lb} for r, lb in zip(st.rows, row_labels)]}
    return out


async def _label_ambiguous(record: dict[str, Any], rows: list[dict[str, Any]], row_labels: list[str | None],
                           labels: list[dict[str, Any]]) -> list[str | None]:
    todo = [i for i, lb in enumerate(row_labels) if lb is None]
    if not todo:
        return row_labels
    names = [lb["name"] for lb in labels]
    listing = "\n".join(f"- {lb['name']}: {lb['description']}" for lb in labels)
    schema = schemas.narration_schema(names)
    out = list(row_labels)

    async def batch(idx: list[int]) -> None:
        content = "TRANSACTIONS\n" + "\n".join(
            f"{i}: {rows[i]['narration'][:160]} | {'debit' if rows[i]['debit'] else 'credit'}" for i in idx)
        instructions = prompts.label_narrations(listing)
        parts = [content, instructions]
        data = await asyncio.to_thread(files.cache_get, "narrations", record["sha256"], parts)
        if data is None:
            data = await llm.structured(schema, llm.messages(content, instructions), "low", name="narrations")
            await asyncio.to_thread(files.cache_put, "narrations", record["sha256"], parts, data)
        for item in data.get("rows", []):
            i = item.get("index")
            if i in idx and item.get("label") in names:
                out[i] = item["label"]

    await asyncio.gather(*(batch(todo[i:i + LABEL_BATCH]) for i in range(0, len(todo), LABEL_BATCH)))
    return out
