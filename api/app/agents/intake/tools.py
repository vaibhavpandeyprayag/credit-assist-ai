"""Validation of the customer's answers in code: type, format, allowed values and range."""
from __future__ import annotations

import re
from typing import Any

from app.services.formatting import inr
from app.services.parsing import parse_date, parse_duration, parse_number
from app.specs.models import ApplicationDetail

__all__ = ["parse_date", "parse_number", "validate", "display"]

YES = {"yes", "y", "yeah", "yep", "true", "haan", "ha"}
NO = {"no", "n", "nope", "false", "nahi"}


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
        # A duration question ('..._years' / '..._months') reads "2 years 3 months" as a whole.
        unit = "years" if detail.key.endswith("_years") else "months" if detail.key.endswith("_months") else None
        v = parse_duration(raw, unit) if unit else None
        if v is None:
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
