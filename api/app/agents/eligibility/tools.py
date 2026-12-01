"""Deterministic evaluation of metrics, slabs, rules and checks with the section 6 evaluator."""
from __future__ import annotations

import ast
import json
import re
from typing import Any

from app.services import face_match
from app.services.formatting import display
from app.specs import expr
from app.specs.expr import UNKNOWN
from app.specs.models import ProductSpec

OPS = {ast.Eq: "=", ast.NotEq: "≠", ast.Lt: "<", ast.LtE: "≤", ast.Gt: ">", ast.GtE: "≥", ast.In: "in",
       ast.NotIn: "not in"}
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def inputs(spec: ProductSpec, details: dict[str, Any], facts: dict[str, dict[str, Any]],
           external: dict[str, Any]) -> dict[str, Any]:
    """Values the rules read. Numeric fields of documents this category does not provide count as 0
    (that income or obligation is not part of this application); other missing values stay Unknown."""
    values: dict[str, Any] = {}
    for f in spec.not_applicable_fields:
        if f.type in ("amount", "number", "integer"):
            values[f.key] = 0
    values.update(external)
    values.update({k: f.get("value") for k, f in facts.items() if f.get("value") is not None})
    values.update({k: v for k, v in details.items() if v is not None})
    return values


def compute_metrics(spec: ProductSpec, values: dict[str, Any]) -> dict[str, Any]:
    """Metrics in dependency order (the compiler sorted them); rounding as the policy states."""
    slabs = spec.slab_rows()
    out: dict[str, Any] = {}
    for m in spec.metrics:
        v = expr.evaluate(m.formula, {**values, **out}, slabs)
        if expr.is_number(v) and m.rounding is not None:
            v = round(v, m.rounding)
        out[m.key] = v
    return out


def _main_comparison(src: str) -> ast.Compare | None:
    tree = expr.parse(src)
    node = tree.body
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_if":
        node = node.args[1]  # the requirement branch
    for n in ast.walk(node):
        if isinstance(n, ast.Compare):
            return n
    return None


def _side(n: ast.AST, ev: expr.Evaluator) -> Any:
    return ev.eval(ast.Expression(body=n))


def evaluate_item(item_id: str, kind: str, text: str, condition: str, outcome: str, waivable: bool,
                  values: dict[str, Any], spec: ProductSpec, citation: dict[str, Any]) -> dict[str, Any]:
    ev = expr.Evaluator(values, spec.slab_rows())
    result = ev.eval(condition)
    status = "Unknown" if result is UNKNOWN else ("Pass" if result else outcome)
    value = limit = op = None
    cmp_ = _main_comparison(condition)
    key = limit_key = ""
    if cmp_ is not None:
        value, limit = _side(cmp_.left, ev), _side(cmp_.comparators[0], ev)
        op = OPS.get(type(cmp_.ops[0]))
        key = cmp_.left.id if isinstance(cmp_.left, ast.Name) else ""
        limit_key = cmp_.comparators[0].id if isinstance(cmp_.comparators[0], ast.Name) else key
    value = None if value is UNKNOWN else value
    limit = None if limit is UNKNOWN else limit
    missing = sorted(k for k in expr.names(condition) if values.get(k) in (None, ""))
    return {"rule_id": item_id, "kind": kind, "text": text, "value": _plain(value), "limit": _plain(limit),
            "operator": op, "value_display": _show(key, value), "limit_display": _show(limit_key, limit),
            # outcome: what the policy says when the rule is not met (Fail or Refer); with `waivable` it decides
            # whether an underwriter may pass an Unknown check on their own authority (services/review.py).
            "status": status, "outcome": outcome, "waivable": waivable, "inputs_missing": missing,
            "inputs_needed": root_inputs(missing, spec, values), "citation": citation}


def root_inputs(keys: list[str], spec: ProductSpec, values: dict[str, Any]) -> list[str]:
    """The values that must be provided for these keys: a missing metric (ltv_pct) or slab output is followed
    through its formula to the missing inputs it reads (valuer_value_inr)."""
    formulas = {m.key: m.formula for m in spec.metrics}
    slab_inputs = {s.output_key: s.input_key for s in spec.slabs}
    out: list[str] = []
    seen: set[str] = set()

    def walk(k: str) -> None:
        if k in seen:
            return
        seen.add(k)
        if k in formulas:
            for n in sorted(expr.names(formulas[k])):
                if values.get(n) in (None, ""):
                    walk(n)
        elif k in slab_inputs:
            if values.get(slab_inputs[k]) in (None, ""):
                walk(slab_inputs[k])
        elif k not in out:
            out.append(k)

    for k in keys:
        walk(k)
    return out


def _plain(v: Any) -> Any:
    if isinstance(v, float):
        return round(v, 4)
    return v


def _show(key: str, v: Any) -> str:
    if v is None:
        return "-"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    if isinstance(v, float):
        v = round(v, 2)
    return display(key, v)


def apply_face_match(results: list[dict[str, Any]], spec: ProductSpec, face: dict[str, Any] | None) -> None:
    """Rows testing the photo match field report the face comparison instead of a Pass/Fail value.
    There is no threshold: a compared face match is Refer (the underwriter judges the confidence), and a
    comparison that could not run (no document, no face, no models) is Unknown."""
    ids = face_match.photo_check_ids(spec)
    for r in results:
        if r["rule_id"] not in ids:
            continue
        compared = bool(face) and face.get("status") == face_match.COMPARED
        confidence = face.get("confidence") if compared else None
        r.update({
            "text": face_match.CHECK_TEXT,
            "value": confidence, "value_display": f"{round(confidence * 100)}% match confidence" if compared else "-",
            "limit": None, "operator": None, "limit_display": face_match.LIMIT_TEXT,
            "status": "Refer" if compared else "Unknown",
            "inputs_missing": [],
            "face_match": face or {"status": face_match.MISSING_DOCUMENT, "note": "The face match was not run."},
        })


ALLOWABLE = ("Unknown", "Refer")  # an underwriter may let these pass; a Fail stays a Fail


def apply_allowances(results: list[dict[str, Any]], allowances: list[dict[str, Any]]) -> None:
    """Checks the underwriter allowed (from the analytics chat) pass with a marker; the field values they
    lack stay as they are. A check that now passes on its own needs no marker; a Fail is never overridden."""
    by_rule = {a["rule_id"]: a for a in allowances or []}
    for r in results:
        a = by_rule.get(r["rule_id"])
        if a and r["status"] in ALLOWABLE:
            r["status_engine"] = r["status"]
            r["status"] = "Pass"
            r["allowed_by"] = {"by": a.get("by"), "at": a.get("at"), "note": a.get("note") or ""}


def outcome(results: list[dict[str, Any]]) -> dict[str, Any]:
    blocking = [r for r in results if r["status"] == "Fail" and not r["waivable"]]
    attention = [r for r in results if r["status"] in ("Refer", "Unknown") or (r["status"] == "Fail" and r["waivable"])]
    if blocking:
        label, can_submit = "Not eligible", False
    elif attention:
        label, can_submit = "Refer to underwriter", True
    else:
        label, can_submit = "Eligible", True
    return {"outcome": label, "can_submit": can_submit, "blocking": [r["rule_id"] for r in blocking],
            "attention": [r["rule_id"] for r in attention],
            "counts": {s: sum(r["status"] == s for r in results) for s in ("Pass", "Fail", "Refer", "Unknown")}}


def numbers_in(text: str) -> set[str]:
    return {n.replace(",", "").rstrip("0").rstrip(".") or "0" for n in NUMBER.findall(text)}


def numbers_ok(explanation: str, results_json: str) -> bool:
    """Every number in the explanation appears in the results (digits compared without separators)."""
    allowed = numbers_in(results_json)
    return numbers_in(explanation) <= allowed


def template(summary: dict[str, Any], results: list[dict[str, Any]]) -> str:
    by_id = {r["rule_id"]: r for r in results}
    if summary["outcome"] == "Not eligible":
        names = ", ".join(by_id[i]["text"].lower() for i in summary["blocking"][:3])
        return (f"The application does not meet the policy on: {names}. The details can be changed and checked "
                "again.")
    if summary["outcome"] == "Refer to underwriter":
        names = ", ".join(by_id[i]["text"].lower() for i in summary["attention"][:3])
        return (f"The application can be submitted. An underwriter will review: {names}"
                + (" and more." if len(summary["attention"]) > 3 else "."))
    return "The application meets every policy check that can be run now. It can be submitted for underwriter review."


def results_json(summary: dict[str, Any], results: list[dict[str, Any]], metrics: dict[str, Any]) -> str:
    shown = {k: display(k, round(v, 2) if isinstance(v, float) else v) for k, v in metrics.items()
             if v is not UNKNOWN and v is not None}
    items = [{**{k: r[k] for k in ("text", "status", "waivable", "value_display", "limit_display", "operator")},
              **({"allowed_by_underwriter": True} if r.get("allowed_by") else {})}
             for r in results]
    return json.dumps({"overall": summary["outcome"], "items": items, "figures_display": shown}, ensure_ascii=False)
