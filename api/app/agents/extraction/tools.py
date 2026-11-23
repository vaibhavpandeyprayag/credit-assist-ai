"""Checks on what the model returned: the snippet must occur in the page text, values are cleaned."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

MAX_SNIPPET = 200
OCR_MATCH = 0.8  # OCR text is imperfect: share of the snippet that must match one block of the page text


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def snippet_found(snippet: str, page_text: str, exact: bool) -> bool:
    s, t = norm(snippet), norm(page_text)
    if not s or not t:
        return False
    if s in t:
        return True
    if exact:
        return False
    m = SequenceMatcher(None, s, t, autojunk=False).find_longest_match(0, len(s), 0, len(t))
    return m.size / len(s) >= OCR_MATCH


def clamp(v: Any) -> float:
    return round(max(0.0, min(float(v), 1.0)), 3) if isinstance(v, (int, float)) else 0.0


def clean(key: str, item: Any, page_texts: dict[int, tuple[str, bool]]) -> tuple[dict[str, Any], str | None]:
    """(fact, reason it was rejected or None). page_texts: page -> (text, is_text_layer)."""
    item = item if isinstance(item, dict) else {}
    value = item.get("value")
    if isinstance(value, str) and not value.strip():
        value = None
    page, snippet = item.get("source_page"), item.get("source_snippet")
    fact = {"value": value, "confidence": clamp(item.get("confidence")) if value is not None else None,
            "source_page": page if isinstance(page, int) and page in page_texts else None,
            "source_snippet": snippet[:MAX_SNIPPET] if isinstance(snippet, str) and snippet else None}
    if value is None:
        return fact, None
    if not fact["source_snippet"]:
        return _rejected(fact), "no source text given"
    pages = [fact["source_page"]] if fact["source_page"] else list(page_texts)
    if not any(snippet_found(fact["source_snippet"], page_texts[p][0], page_texts[p][1]) for p in pages):
        return _rejected(fact), "source text not found on the page"
    return fact, None


def _rejected(fact: dict[str, Any]) -> dict[str, Any]:
    return {**fact, "value": None, "confidence": None}
