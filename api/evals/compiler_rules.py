"""Eval: does the spec compiler turn the policy's eligibility rule tables into the right rules?

For each (product, category) in cases/compiler_rules.json the compiled spec is graded on:
- rule_recall: expected rule IDs present in the spec
- outcome_accuracy / waivable_accuracy: among present rules, "if not met" and waivable as the policy states
- probe_accuracy: the compiled condition gives the expected pass/fail on hand-picked inputs at the threshold
  (metrics and slabs are computed from the spec, as eligibility does), so a wrong operator, threshold or slab fails
- unexpected_rules: product rule IDs (XX-ELG-nn) compiled although not expected, or listed as absent
Clause rules (P09-7.1, P04a-3.4.2, ...) are not graded.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.agents.eligibility.tools import compute_metrics
from app.specs import compiler, expr
from app.specs.expr import UNKNOWN
from app.specs.models import ProductSpec

CASES = Path(__file__).resolve().parent / "cases" / "compiler_rules.json"
GRADED_ID = re.compile(r"^(HL|PL|MS)-ELG-\d+$")


def probe(spec: ProductSpec, condition: str, inputs: dict[str, Any]) -> Any:
    """The condition's result for these inputs; metrics the inputs do not give are computed from the spec."""
    base = {**spec.implied, **inputs}
    others = spec.model_copy(update={"metrics": [m for m in spec.metrics if m.key not in base]})
    metrics = {k: v for k, v in compute_metrics(others, base).items() if v is not UNKNOWN and v is not None}
    return expr.evaluate(condition, {**base, **metrics}, spec.slab_rows())


def grade_case(spec: ProductSpec | None, case: dict[str, Any]) -> dict[str, Any]:
    name = f"{case['product_id']} / {case['category']}"
    expected = case["rules"]
    if spec is None:
        return {"case": name, "error": "spec not compiled (product or category not found)",
                "expected": len(expected), "present": 0, "outcome_ok": 0, "waivable_ok": 0,
                "probes": 0, "probes_ok": 0, "unexpected": [], "failures": [], "rules": []}
    compiled = {r.rule_id: r for r in spec.rules}
    failures: list[str] = []
    rows: list[dict[str, Any]] = []  # one per expected rule, then each unexpected one: shown in the run details
    present = outcome_ok = waivable_ok = probes = probes_ok = 0
    for exp in expected:
        rule = compiled.get(exp["rule_id"])
        probes += len(exp["probes"])
        row: dict[str, Any] = {"rule_id": exp["rule_id"], "status": "missing", "text": None, "condition": None,
                               "outcome": None, "expected_outcome": exp["outcome"], "waivable": None,
                               "expected_waivable": exp["waivable"], "probes": []}
        rows.append(row)
        if rule is None:
            failures.append(f"{exp['rule_id']}: missing")
            continue
        present += 1
        row.update(text=rule.text, condition=rule.condition, outcome=rule.outcome, waivable=rule.waivable)
        ok = True
        if rule.outcome == exp["outcome"]:
            outcome_ok += 1
        else:
            ok = False
            failures.append(f"{exp['rule_id']}: outcome {rule.outcome}, expected {exp['outcome']}")
        if rule.waivable == exp["waivable"]:
            waivable_ok += 1
        else:
            ok = False
            failures.append(f"{exp['rule_id']}: waivable {rule.waivable}, expected {exp['waivable']}")
        for inputs, want in exp["probes"]:
            try:
                got = probe(spec, rule.condition, inputs)
            except expr.ExprError as e:
                got = f"error: {e}"
            shown = "Unknown" if got is UNKNOWN else got
            row["probes"].append({"inputs": inputs, "expected": want, "got": shown, "ok": got is want})
            if got is want:
                probes_ok += 1
            else:
                ok = False
                failures.append(f"{exp['rule_id']}: {inputs} -> {shown}, expected {want} (condition: {rule.condition})")
        row["status"] = "ok" if ok else "wrong"
    known = {e["rule_id"] for e in expected}
    unexpected = sorted(i for i in compiled if GRADED_ID.match(i) and (i not in known or i in case["absent"]))
    failures += [f"{i}: compiled but not expected for this category" for i in unexpected]
    rows += [{"rule_id": i, "status": "unexpected", "text": compiled[i].text, "condition": compiled[i].condition,
              "outcome": compiled[i].outcome, "expected_outcome": None, "waivable": compiled[i].waivable,
              "expected_waivable": None, "probes": []} for i in unexpected]
    return {"case": name, "corpus_hash": spec.corpus_hash, "expected": len(expected), "present": present,
            "outcome_ok": outcome_ok, "waivable_ok": waivable_ok, "probes": probes, "probes_ok": probes_ok,
            "unexpected": unexpected, "failures": failures, "rules": rows}


def _ratio(num: int, den: int) -> float:
    return round(num / den, 4) if den else 1.0


async def run(progress: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """`progress`, if given, is called after each case with {done, total, label, ok, detail}."""
    data = json.loads(CASES.read_text(encoding="utf-8"))
    cases = []
    for case in data["cases"]:
        spec = await compiler.compile_spec(case["product_id"], case["category"])
        cases.append(grade_case(spec, case))
        if progress:
            c = cases[-1]
            progress({"done": len(cases), "total": len(data["cases"]), "label": c["case"],
                      "ok": not c["failures"] and not c.get("error"),
                      "detail": c.get("error") or f"{c['present']}/{c['expected']} rules found, "
                                                  f"{c['probes_ok']}/{c['probes']} threshold checks correct, "
                                                  f"{len(c['failures'])} failed checks"})
    total = lambda k: sum(c[k] for c in cases)  # noqa: E731
    scores = {
        "rule_recall": _ratio(total("present"), total("expected")),
        "outcome_accuracy": _ratio(total("outcome_ok"), total("present")),
        "waivable_accuracy": _ratio(total("waivable_ok"), total("present")),
        "probe_accuracy": _ratio(total("probes_ok"), total("probes")),
        "unexpected_rules": sum(len(c["unexpected"]) for c in cases),
    }
    th = data["thresholds"]
    passed = all(scores[k] >= th[k] for k in th if k != "unexpected_rules") \
        and scores["unexpected_rules"] <= th["unexpected_rules"] and not any(c.get("error") for c in cases)
    return {"eval": "compiler_rules", "passed": passed, "scores": scores, "thresholds": th, "cases": cases}
