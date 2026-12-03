"""Parsing typed numbers and dates (shared by the agents that read the user's answers)."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

UNITS = {"crore": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "l": 1e5, "k": 1e3,
         "thousand": 1e3}
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y")


def parse_number(raw: Any) -> float | None:
    """'25 lakh' -> 2500000, '₹25,00,000' -> 2500000, '1.5 cr' -> 15000000, '35 years' -> 35."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).lower().replace(",", "").replace("₹", " ").replace("rs.", " ").replace("inr", " ")
    m = NUMBER.search(text)
    if not m:
        return None
    value = float(m.group())
    unit = re.match(r"\s*([a-z]+)", text[m.end():])
    if unit and unit.group(1) in UNITS:
        value *= UNITS[unit.group(1)]
    return value


DURATION = re.compile(r"(\d+(?:\.\d+)?)\s*(years?|yrs?|y|months?|mos?|m)\b")


def parse_duration(raw: Any, unit: str) -> float | None:
    """'2 years 3 months' -> 2.25 (unit 'years') or 27 (unit 'months'); None when no years/months are written."""
    parts = DURATION.findall(str(raw).lower())
    if not parts:
        return None
    months = sum(float(n) * (12 if u.startswith("y") else 1) for n, u in parts)
    return months / 12 if unit == "years" else months


def parse_date(raw: Any) -> str | None:
    text = re.sub(r"\s+", " ", str(raw).strip().replace(",", ""))
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None
