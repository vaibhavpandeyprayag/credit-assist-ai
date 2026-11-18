"""Check extracted values against the extraction spec and flag what needs human review.

Rules in the spec are plain language; the few phrasings used there are recognised here.
"""
import re
from datetime import date
from typing import Any

from app.agents.models import FieldResult

REQUIRED_WHEN = re.compile(r"Required when (\w+) is (\w+)\.")
APPLIES_WHEN = re.compile(r"Applies only when (\w+) is (\w+)\.")
NOT_AFTER_TODAY = re.compile(r"Must not be after today")
NOT_BEFORE_TODAY = re.compile(r"Must not be before the verification date")
ON_OR_AFTER = re.compile(r"Must be on or after (\w+)")
NOT_EXCEED = re.compile(r"Must not exceed (\w+)")


def _empty(v: Any) -> bool:
    return v is None or v == "" or v == []


def _as_date(v: Any) -> date | None:
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


def check_fields(specs: list[dict[str, Any]], results: list[FieldResult]) -> None:
    """Set `applicable` and `flags` on each result, in place."""
    by_key = {r.key: r for r in results}
    for spec in specs:
        r = by_key.get(spec["key"])
        if r is None:
            continue
        validation = spec.get("validation") or {}
        rule = validation.get("rule") or ""
        required = spec.get("required", False)

        condition = REQUIRED_WHEN.search(rule) or APPLIES_WHEN.search(rule)
        if condition:
            other = by_key.get(condition.group(1))
            applies = other is not None and other.value == condition.group(2)
            r.applicable = applies
            if not applies:
                r.flags = []
                continue
            required = required or bool(REQUIRED_WHEN.search(rule))

        r.flags = [*r.flags, *_flags(spec, validation, rule, required, r, by_key)]  # keep extractor flags


def _flags(spec, validation, rule, required, r: FieldResult, by_key) -> list[str]:
    if _empty(r.value):
        return ["Not found in the document."] if required else []

    flags: list[str] = []
    if r.confidence is not None and r.confidence < r.min_confidence:
        flags.append(f"Low confidence ({r.confidence:.2f}; needs {r.min_confidence:.2f}).")

    kind, v = spec["type"], r.value
    if kind == "date" and _as_date(v) is None:
        flags.append("Not a valid date (expected YYYY-MM-DD).")
    if kind == "number" and not isinstance(v, (int, float)):
        flags.append("Not a number.")
    if kind == "enum" and v not in (spec.get("enum_values") or []):
        flags.append("Unexpected value.")
    if isinstance(v, str) and validation.get("pattern") and not re.fullmatch(validation["pattern"], v):
        flags.append("Not in the expected format.")
    if isinstance(v, (int, float)):
        if validation.get("min") is not None and v < validation["min"]:
            flags.append(f"Below the minimum of {validation['min']:g}.")
        if validation.get("max") is not None and v > validation["max"]:
            flags.append(f"Above the maximum of {validation['max']:g}.")

    d = _as_date(v) if kind == "date" else None
    if d and NOT_AFTER_TODAY.search(rule) and d > date.today():
        flags.append("Date is in the future.")
    if d and NOT_BEFORE_TODAY.search(rule) and d < date.today():
        flags.append("Document has expired.")
    if d and (m := ON_OR_AFTER.search(rule)):
        other = _as_date(getattr(by_key.get(m.group(1)), "value", None))
        if other and d < other:
            flags.append(f"Earlier than {m.group(1).replace('_', ' ')}.")
    if isinstance(v, (int, float)) and (m := NOT_EXCEED.search(rule)):
        other = getattr(by_key.get(m.group(1)), "value", None)
        if isinstance(other, (int, float)) and v > other:
            flags.append(f"More than {m.group(1).replace('_', ' ')}.")
    return flags
