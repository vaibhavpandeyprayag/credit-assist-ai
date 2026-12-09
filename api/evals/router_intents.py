"""Eval: does the router send each typed message to the right place?

- intent_accuracy: router.route sends a typed message at a step to the expected node (qna, the step's node,
  product or other); this is graded rather than router.classify's kind, because at a step "apply" and "answer"
  lead to the same node
- typed_accuracy: router.typed_action picks the expected button action (and detail key, when the case gives one)
- false_submits: typed messages turned into "submit" when that was not asked for (must be 0)
- errors: the total number of cases with a wrong answer (shown, not graded: the two accuracies grade them).
  A model call that fails both attempts makes the router fall back (classify: answer/qna; typed_action: none),
  so it counts here as a wrong answer. Cases run one at a time, `pause_seconds` apart, to stay under the
  provider's per-minute limits.
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.agents.orchestrator import router
from app.agents.orchestrator.graph import TYPED_ACTIONS
from app.agents.orchestrator.state import AppState, Turn

CASES = Path(__file__).resolve().parent / "cases" / "router_intents.json"


async def _intent(case: dict[str, Any]) -> dict[str, Any]:
    history = [{"role": "assistant", "text": case["last"]}] if case["last"] else []
    state = AppState(session_id="eval-router", pending_step=case["step"], history=history,
                     turn=Turn(message=case["message"]))
    got = await router.route(state)
    return {**case, "got": got, "ok": got == case["expected"]}


async def _typed(case: dict[str, Any], contexts: dict[str, str]) -> dict[str, Any]:
    data = await router.typed_action(case["step"], case["message"], contexts[case["context"]],
                                     TYPED_ACTIONS[case["step"]])
    got = data["action"] if data else "none"
    ok = got == case["expected"] and ("key" not in case or (data or {}).get("key") == case["key"])
    return {**case, "got": got, "got_key": (data or {}).get("key"), "ok": ok}


async def run(progress: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """`progress`, if given, is called after each case with {done, total, label, ok, detail}."""
    data = json.loads(CASES.read_text(encoding="utf-8"))
    pause = data["pause_seconds"]
    total = len(data["intents"]) + len(data["typed"])

    def step(kind: str, r: dict[str, Any], done: int) -> None:
        if progress:
            expected = r["expected"] + (f" (key {r['key']})" if "key" in r else "")
            progress({"done": done, "total": total, "label": f"{kind} [{r['step']}] {r['message']}", "ok": r["ok"],
                      "detail": f"got {r['got']}, expected {expected}"})

    intents, typed = [], []
    for c in data["intents"]:
        intents.append(await _intent(c))
        step("Route", intents[-1], len(intents))
        await asyncio.sleep(pause)
    for c in data["typed"]:
        typed.append(await _typed(c, data["contexts"]))
        step("Typed", typed[-1], len(intents) + len(typed))
        await asyncio.sleep(pause)
    scores = {
        "intent_accuracy": round(sum(r["ok"] for r in intents) / len(intents), 4),
        "typed_accuracy": round(sum(r["ok"] for r in typed) / len(typed), 4),
        "false_submits": sum(r["got"] == "submit" and r["expected"] != "submit" for r in typed),
        "errors": sum(not r["ok"] for r in intents + typed),
    }
    th = data["thresholds"]
    passed = scores["intent_accuracy"] >= th["intent_accuracy"] and scores["typed_accuracy"] >= th["typed_accuracy"] \
        and scores["false_submits"] <= th["false_submits"]
    failures = [f"intent [{r['step']}] {r['message']!r}: got {r['got']}, expected {r['expected']}"
                for r in intents if not r["ok"]]
    failures += [f"typed [{r['step']}] {r['message']!r}: got {r['got']} (key {r['got_key']}), expected "
                 f"{r['expected']}" + (f" (key {r['key']})" if "key" in r else "") for r in typed if not r["ok"]]
    return {"eval": "router_intents", "passed": passed, "scores": scores, "thresholds": th,
            "cases": [{"failures": failures, "intents": intents, "typed": typed}]}
