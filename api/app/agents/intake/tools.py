"""Validation of the customer's answers in code: type, format, allowed values and range."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.services.formatting import inr
from app.specs.models import ApplicationDetail

UNITS = {"crore": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "l": 1e5, "k": 1e3,
         "thousand": 1e3}
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
YES = {"yes", "y", "yeah", "yep", "true", "haan", "ha"}
NO = {"no", "n", "nope", "false", "nahi"}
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


def parse_date(raw: Any) -> str | None:
    text = re.sub(r"\s+", " ", str(raw).strip().replace(",", ""))
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _fmt(d: ApplicationDetail, v: float) -> str:
    return inr(v) if d.type == "amount" else (str(int(v)) if float(v).is_integer() else f"{v:g}")


def validate(detail: ApplicationDetail, raw: Any) -> tuple[bool, Any, str]:
    """(ok, value, message). The message says what is wrong and what to do."""
    if raw is None or str(raw).strip() == "":
        return False, None, "Please type an answer."
    t = detail.type
    if t == "enum":
        text = str(raw).strip().casefold()
        for option in detail.allowed_values:
            if option.casefold() == text or re.sub(r"\s+", "", option.casefold()) == re.sub(r"\s+", "", text):
                return True, option, ""
        lowered = {o.casefold(): o for o in detail.allowed_values}
        if text in YES and "yes" in lowered:
            return True, lowered["yes"], ""
        if text in NO and "no" in lowered:
            return True, lowered["no"], ""
        matches = [o for o in detail.allowed_values if o.casefold() in text]
        if len(matches) == 1:
            return True, matches[0], ""
        return False, None, "Please choose one of: " + ", ".join(detail.allowed_values) + "."
    if t in ("integer", "number", "amount"):
        v = parse_number(raw)
        if v is None:
            return False, None, "Please enter a number" + (" in rupees, like 25 lakh." if t == "amount" else ".")
        if t == "integer":
            if not float(v).is_integer():
                return False, None, "Please enter a whole number."
            v = int(v)
        elif t == "amount":
            v = round(v, 2)
        if v < 0:
            return False, None, "Please enter a positive number."
        if detail.min_value is not None and v < detail.min_value:
            return False, None, f"The policy accepts {_fmt(detail, detail.min_value)} or more. Please check the value."
        if detail.max_value is not None and v > detail.max_value:
            return False, None, f"The policy accepts up to {_fmt(detail, detail.max_value)}. Please check the value."
        return True, v, ""
    if t == "date":
        v = parse_date(raw)
        return (True, v, "") if v else (False, None, "Please enter a date like 20-06-2000.")
    text = str(raw).strip()
    if len(text) > 300:
        return False, None, "Please keep the answer under 300 characters."
    return True, text, ""


def display(detail: ApplicationDetail, value: Any) -> str:
    if value is None:
        return "-"
    if detail.type in ("integer", "number", "amount") and isinstance(value, (int, float)):
        return _fmt(detail, value)
    return str(value)
