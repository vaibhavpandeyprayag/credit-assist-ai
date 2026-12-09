"""Eval runs for the Admin Evals page, saved in the MongoDB `eval_runs` collection.

One document per run of one eval, from the page or from `python -m evals.run`:

    _id / run_id   "router_intents-20261209T070505Z"  the eval and the UTC time it finished (-1, -2 if taken)
    eval_id        "router_intents" | "compiler_rules"
    eval_name      "Router" | "Spec compiler"
    source         "page" | "cli"
    started_by     the admin who started it from the page (None from the command line)
    started_at, finished_at, duration_ms
    fresh          compiler eval: the specs were compiled again (False: the cached specs were graded)
    passed         every score met its threshold
    scores         [{name, value, threshold, at_most, ok}]
    cases          every case graded, as the eval returns it

A run started from the page executes in this API process as a background task. Its progress is kept in memory, so
it is seen only through this process and is lost on restart; one run per eval at a time. The router eval makes
model calls (about 4 minutes); the compiler eval grades the cached specs.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

from app.db import EVAL_RUNS, collection

log = logging.getLogger(__name__)

# The evals in api/evals that can be listed and run, with the name saved in their runs (the page has its own
# titles and descriptions).
EVAL_NAMES = {"router_intents": "Router", "compiler_rules": "Spec compiler"}
EVAL_IDS = tuple(EVAL_NAMES)
RUN_ID_PATTERN = r"^(" + "|".join(EVAL_IDS) + r")-\d{8}T\d{6}Z(-\d+)?$"
MAX_RUNS = 100  # newest runs listed per eval
# Count scores pass when they are at most the threshold; every other score passes when it is at least the threshold.
AT_MOST = {"unexpected_rules", "false_submits", "llm_failures", "errors"}
LIST_FIELDS = {"cases": 0}  # the run lists leave out the cases (the details have them)

_jobs: dict[str, dict[str, Any]] = {}  # eval id -> the latest run started from the page
_tasks: set[asyncio.Task] = set()
_indexed = False


class AlreadyRunning(Exception):
    """This eval is already running."""


# ---------- saved runs ----------
def _scores(result: dict[str, Any]) -> list[dict[str, Any]]:
    thresholds = result.get("thresholds") or {}
    out = []
    for name, value in (result.get("scores") or {}).items():
        th = thresholds.get(name)
        at_most = name in AT_MOST
        ok = None if th is None or value is None else (value <= th if at_most else value >= th)
        out.append({"name": name, "value": value, "threshold": th, "at_most": at_most, "ok": ok})
    return out


def _col():
    global _indexed
    col = collection(EVAL_RUNS)
    if not _indexed:
        col.create_index([("eval_id", 1), ("finished_at", DESCENDING)])  # one eval's runs, newest first
        _indexed = True
    return col


def save_run(result: dict[str, Any], source: str, started_at: datetime, fresh: bool = False,
             started_by: str | None = None) -> str:
    """Save one eval's result (as evals/*.run returns it); returns its run_id."""
    eval_id = result["eval"]
    finished = datetime.now(timezone.utc)
    doc = {"eval_id": eval_id, "eval_name": EVAL_NAMES.get(eval_id, eval_id), "source": source,
           "started_by": started_by, "started_at": started_at, "finished_at": finished,
           "duration_ms": round((finished - started_at).total_seconds() * 1000),
           "fresh": fresh, "passed": bool(result["passed"]), "scores": _scores(result),
           "cases": result.get("cases") or []}
    base, n = f"{eval_id}-{finished:%Y%m%dT%H%M%SZ}", 0
    while True:
        run_id = base if n == 0 else f"{base}-{n}"
        try:
            _col().insert_one({"_id": run_id, "run_id": run_id, **doc})
            return run_id
        except DuplicateKeyError:  # another run of this eval finished in the same second
            n += 1


def _public(doc: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in doc.items() if k != "_id"}


def runs(eval_id: str) -> dict[str, Any]:
    """One eval's saved runs (newest first, without their cases) and the run started from the page, if any."""
    docs = _col().find({"eval_id": eval_id}, LIST_FIELDS).sort("finished_at", DESCENDING).limit(MAX_RUNS)
    return {"runs": [_public(d) for d in docs], "job": _jobs.get(eval_id)}


def run_detail(eval_id: str, run_id: str) -> dict[str, Any] | None:
    """One saved run of one eval, with every case (None if there is no such run)."""
    doc = _col().find_one({"_id": run_id, "eval_id": eval_id})
    return _public(doc) if doc else None


# ---------- runs started from the page ----------
def job(eval_id: str) -> dict[str, Any] | None:
    return _jobs.get(eval_id)


def start(eval_id: str, started_by: str) -> dict[str, Any]:
    """Start the eval in the background; its progress is in job(eval_id). Raises AlreadyRunning."""
    current = _jobs.get(eval_id)
    if current and current["status"] == "running":
        raise AlreadyRunning(eval_id)
    state: dict[str, Any] = {"eval": eval_id, "status": "running", "started_at": datetime.now(timezone.utc),
                             "finished_at": None, "done": 0, "total": None, "steps": [], "run_id": None,
                             "passed": None, "error": None}
    _jobs[eval_id] = state
    task = asyncio.get_running_loop().create_task(_run(eval_id, state, started_by))
    _tasks.add(task)  # keep a reference until it is done
    task.add_done_callback(_tasks.discard)
    return state


async def _run(eval_id: str, state: dict[str, Any], started_by: str) -> None:
    def progress(step: dict[str, Any]) -> None:
        state["done"], state["total"] = step["done"], step["total"]
        state["steps"].append({k: step[k] for k in ("label", "ok", "detail")})

    try:
        from evals import compiler_rules, router_intents  # the eval package next to app/ (api/evals)

        runner = {"compiler_rules": compiler_rules.run, "router_intents": router_intents.run}[eval_id]
        result = await runner(progress)
        run_id = await asyncio.to_thread(save_run, result, "page", state["started_at"], False, started_by)
        state.update(status="done", run_id=run_id, passed=bool(result["passed"]))
    except Exception:  # noqa: BLE001 - shown on the page; the details are in the log
        log.exception("Eval %s failed", eval_id)
        state.update(status="error", error="The eval stopped with an error. The Logs page has the details.")
    finally:
        state["finished_at"] = datetime.now(timezone.utc)
