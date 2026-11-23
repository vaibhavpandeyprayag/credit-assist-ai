"""Prompt content for a file, and grouping page labels into segments."""
from __future__ import annotations

from typing import Any

from app.agents.classification.schemas import UNKNOWN
from app.services.pages import content_parts  # noqa: F401  (re-exported for the agent)


def page_labels(data: dict[str, Any], numbers: list[int], doc_ids: set[str]) -> list[dict[str, Any]]:
    by_page: dict[int, dict[str, Any]] = {}
    for item in data.get("pages") or []:
        if isinstance(item, dict) and isinstance(item.get("page"), int):
            by_page.setdefault(item["page"], item)
    out = []
    for n in numbers:
        item = by_page.get(n) or {}
        doc_id = item.get("doc_id") if item.get("doc_id") in doc_ids else UNKNOWN
        conf = item.get("confidence")
        conf = round(max(0.0, min(float(conf), 1.0)), 3) if isinstance(conf, (int, float)) else 0.0
        out.append({"page": n, "doc_id": doc_id, "confidence": conf})
    return out


def segments(labels: list[dict[str, Any]], threshold: float) -> list[dict[str, Any]]:
    """Consecutive pages with the same doc_id form a segment; its confidence is its weakest page.
    Segments at or above the threshold are assigned; the rest wait in the unassigned tray."""
    runs: list[dict[str, Any]] = []
    for lb in labels:
        if runs and runs[-1]["doc_id"] == lb["doc_id"]:
            runs[-1]["pages"].append(lb["page"])
            runs[-1]["confidences"].append(lb["confidence"])
        else:
            runs.append({"doc_id": lb["doc_id"], "pages": [lb["page"]], "confidences": [lb["confidence"]]})
    out = []
    for i, run in enumerate(runs):
        suggested = None if run["doc_id"] == UNKNOWN else run["doc_id"]
        confidence = min(run["confidences"])
        auto = suggested is not None and confidence >= threshold
        out.append({"segment": i, "pages": run["pages"], "suggested": suggested, "confidence": confidence,
                    "doc_id": suggested if auto else None, "by": "ai" if auto else None})
    return out
