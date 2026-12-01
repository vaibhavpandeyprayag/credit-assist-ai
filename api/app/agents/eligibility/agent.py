"""Eligibility agent: evaluate the compiled metrics, slabs, rules and cross-checks for (product, category)
in dependency order with the section 6 evaluator. The LLM only writes the explanation from the results
JSON; an explanation with a number not in the results is regenerated once, then replaced by a template."""
from __future__ import annotations

from typing import Any

from app import llm
from app.agents.eligibility import prompts, tools
from app.specs.expr import UNKNOWN
from app.specs.models import ProductSpec


def evaluate(spec: ProductSpec, details: dict[str, Any], facts: dict[str, dict[str, Any]],
             external: dict[str, Any], face: dict[str, Any] | None = None) -> dict[str, Any]:
    """`face` is the identity-vs-PAN face comparison (services.face_match.compare); it decides the
    photo match checks."""
    values = tools.inputs(spec, details, facts, external)
    metrics = tools.compute_metrics(spec, values)
    values = {**values, **{k: v for k, v in metrics.items() if v is not UNKNOWN}}
    results = [tools.evaluate_item(r.rule_id, "rule", r.text, r.condition, r.outcome, r.waivable, values, spec,
                                   spec.citation(r.source_chunk_id)) for r in spec.rules]
    results += [tools.evaluate_item(c.check_id, "check", f"Cross-check of {', '.join(c.fields)}", c.condition,
                                    c.outcome, False, values, spec, spec.citation(c.source_chunk_id))
                for c in spec.cross_checks]
    tools.apply_face_match(results, spec, face)
    summary = tools.outcome(results)
    figures = {k: (None if v is UNKNOWN else v) for k, v in metrics.items()}
    return {**summary, "results": results, "metrics": figures, "face_match": face}


def allow(result: dict[str, Any], allowances: list[dict[str, Any]]) -> dict[str, Any]:
    """The result with the underwriter's allowances applied (allowed checks pass, marked) and the outcome
    summarised again. The explanation is kept; regenerate it with explain() when the outcome changed."""
    results = [dict(r) for r in result.get("results", [])]
    tools.apply_allowances(results, allowances)
    return {**result, **tools.outcome(results), "results": results}


async def explain(result: dict[str, Any]) -> str:
    data = tools.results_json(result, result["results"], {k: v for k, v in result["metrics"].items() if v is not None})
    for _ in range(2):
        try:
            text = (await llm.text(llm.messages(f"RESULTS (JSON)\n{data}", prompts.EXPLAIN), "medium")).strip()
        except llm.LLMError:
            break
        if text and tools.numbers_ok(text, data):
            return text
    return tools.template(result, result["results"])
