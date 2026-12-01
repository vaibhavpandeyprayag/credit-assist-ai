"""Deterministic parts of the revert follow-up: cleaning the plan, validating values, what is still missing."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from app.agents.revert_follower.schemas import RequestItem
from app.services.formatting import display, inr
from app.services.parsing import parse_date, parse_number

MAX_ITEMS = 8
MAX_TEXT = 500
OCR_MATCH = 0.8  # share of a snippet that must match one block of OCR text
NUMERIC = ("amount", "number", "integer", "percent")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "item"


def clean_plan(items: list[RequestItem], catalog: dict[str, dict[str, Any]], reason: str,
               unknown: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Requests as plain dicts: unique ids, keys only from the catalog (with the catalog's type), at most
    MAX_ITEMS. An empty plan becomes one free-text request for what the remark asks.
    A value tied to an Unknown check but given no key gets the check's input, when exactly one is unasked."""
    checks = {u["rule_id"]: u for u in unknown or []}
    out: list[dict[str, Any]] = []
    ids: set[str] = set()
    keys = {it.key for it in items if it.kind == "value" and it.key in catalog}
    used: set[str] = set()
    for it in items:
        rule_ids = [r for r in it.rule_ids if r in checks]
        key = it.key if it.key in catalog and it.kind == "value" and it.key not in used else None
        if key is None and it.kind == "value" and rule_ids:
            open_keys = [k for r in rule_ids for k in checks[r]["keys"] if k not in keys and k not in used]
            if len(set(open_keys)) == 1:
                key = open_keys[0]
        if key:
            used.add(key)
        item_type = it.type if it.kind == "value" else "text"
        allowed = [v for v in it.allowed_values if v.strip()]
        if key:
            item_type = catalog[key]["type"]
            allowed = catalog[key].get("allowed_values") or allowed
        if item_type == "enum" and not allowed:
            item_type = "text"
        rid = _slug(it.id or it.label)
        while rid in ids:
            rid += "_x"
        ids.add(rid)
        out.append({"id": rid, "label": it.label.strip()[:120] or rid, "kind": it.kind, "type": item_type,
                    "key": key, "allowed_values": allowed if item_type == "enum" else [],
                    "asked_because": it.asked_because.strip()[:300], "rule_ids": rule_ids})
        if len(out) == MAX_ITEMS:
            break
    if not out:
        out.append({"id": "requested_information", "label": "The information the underwriter asked for",
                    "kind": "value", "type": "text", "key": None, "allowed_values": [],
                    "asked_because": reason.strip()[:300], "rule_ids": []})
    return out


def complete_plan(requests: list[dict[str, Any]], unknown: list[dict[str, Any]],
                  catalog: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Every input of an Unknown check the plan targets is asked for: missing ones are added (in code, so
    a check the underwriter asked about cannot stay Unknown for want of a request)."""
    asked = {r["key"] for r in requests if r.get("key")}
    targeted = {i for r in requests for i in r.get("rule_ids", [])}
    out = list(requests)
    ids = {r["id"] for r in out}
    for u in unknown:
        if u["rule_id"] not in targeted:
            continue
        for k in u["keys"]:
            if k in asked or k not in catalog or len(out) >= MAX_ITEMS:
                continue
            asked.add(k)
            rid = _slug(k.removesuffix("_inr"))
            while rid in ids:
                rid += "_x"
            ids.add(rid)
            c = catalog[k]
            out.append({"id": rid, "label": c["label"], "kind": "value", "type": c["type"], "key": k,
                        "allowed_values": c.get("allowed_values") or [], "rule_ids": [u["rule_id"]],
                        "asked_because": f"needed for {u['rule_id']} {u['text']}"})
    return out


def validate(item: dict[str, Any], raw: Any) -> tuple[bool, Any, str]:
    """(ok, value, message). The message says what is wrong and what to send instead."""
    if raw is None or str(raw).strip() == "":
        return False, None, f"Please give the {item['label'].lower()}."
    t = item["type"]
    if t in NUMERIC:
        v = parse_number(str(raw).replace("%", " "))
        if v is None:
            return False, None, f"{item['label']}: please give a number" + (
                " in rupees, like 85 lakh." if t == "amount" else ".")
        if v < 0:
            return False, None, f"{item['label']}: please give a positive number."
        if t == "integer":
            if not float(v).is_integer():
                return False, None, f"{item['label']}: please give a whole number."
            v = int(v)
        elif t == "percent" and v > 1000:
            return False, None, f"{item['label']}: please give the percentage, like 72%."
        return True, round(v, 2) if isinstance(v, float) else v, ""
    if t == "date":
        v = parse_date(raw)
        return (True, v, "") if v else (False, None, f"{item['label']}: please give a date like 15-01-2026.")
    if t == "enum":
        text = str(raw).strip().casefold()
        match = next((o for o in item["allowed_values"] if o.casefold() == text), None) or next(
            (o for o in item["allowed_values"] if o.casefold() in text), None)
        return (True, match, "") if match else (
            False, None, f"{item['label']}: please choose one of {', '.join(item['allowed_values'])}.")
    text = str(raw).strip()
    if len(text) > MAX_TEXT:
        return False, None, f"{item['label']}: please keep it under {MAX_TEXT} characters."
    return True, text, ""


def show(item: dict[str, Any], value: Any) -> str:
    """A value as shown to the RM and in the report (masked)."""
    if value is None:
        return "-"
    if item.get("key"):
        return display(item["key"], value)
    if item["type"] == "amount" and isinstance(value, (int, float)):
        return inr(value)
    if item["type"] == "percent" and isinstance(value, (int, float)):
        return f"{value:g}%"
    return display(item["id"], value)


def missing(requests: list[dict[str, Any]], values: dict[str, Any], documents: list[dict[str, Any]]) -> list[dict]:
    """Requests not yet answered: values without a value, documents without a file."""
    sent = {i for d in documents for i in d.get("request_ids", [])}
    return [r for r in requests if (r["id"] not in values if r["kind"] == "value" else r["id"] not in sent)]


def requests_text(requests: list[dict[str, Any]], values: dict[str, Any] | None = None) -> str:
    lines = []
    for r in requests:
        kind = "document to upload" if r["kind"] == "document" else r["type"]
        opts = f"; options: {', '.join(r['allowed_values'])}" if r["allowed_values"] else ""
        got = f"; current answer: {values[r['id']]['display']}" if values and r["id"] in values else ""
        lines.append(f"- {r['id']}: {r['label']} ({kind}{opts}{got})")
    return "REQUESTS\n" + "\n".join(lines)


def clamp(v: Any) -> float:
    return round(max(0.0, min(float(v), 1.0)), 3) if isinstance(v, (int, float)) else 0.0


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def snippet_found(snippet: str | None, page_text: str, exact: bool) -> bool:
    """The value's source text occurs on the page (OCR text may differ slightly)."""
    s, t = _norm(snippet or ""), _norm(page_text)
    if not s or not t:
        return False
    if s in t:
        return True
    if exact:
        return False
    m = SequenceMatcher(None, s, t, autojunk=False).find_longest_match(0, len(s), 0, len(t))
    return m.size / len(s) >= OCR_MATCH
