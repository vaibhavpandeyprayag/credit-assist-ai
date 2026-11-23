"""Classification agent: one LLM call per file over all its pages; labels are the compiled doc_ids
(with name and hint) plus 'unknown'. Results are cached by file hash."""
from __future__ import annotations

import asyncio
from typing import Any

from app import llm
from app.agents.classification import prompts, tools
from app.agents.classification.schemas import page_labels_schema
from app.config import settings
from app.services import files
from app.specs.models import DocumentSpec


async def classify(record: dict[str, Any], documents: list[DocumentSpec]) -> list[dict[str, Any]]:
    """Segments [{segment, pages, suggested, confidence, doc_id, by}] for one stored file."""
    pages = await asyncio.to_thread(files.pages, record)
    numbers = [p.number for p in pages]
    labels = "\n".join(f"- {d.doc_id}: {d.name}. {d.hint}" for d in documents)
    instructions = prompts.instructions(labels, ", ".join(map(str, numbers)))
    schema = page_labels_schema([d.doc_id for d in documents])
    parts = [instructions, schema]
    data = await asyncio.to_thread(files.cache_get, "classification", record["sha256"], parts)
    if data is None:
        msgs = llm.messages(tools.content_parts(record["name"], pages), instructions)
        data = await llm.structured(schema, msgs, "low", name="page_labels")
        await asyncio.to_thread(files.cache_put, "classification", record["sha256"], parts, data)
    labels_ = tools.page_labels(data, numbers, {d.doc_id for d in documents})
    return tools.segments(labels_, settings.classify_confidence)
