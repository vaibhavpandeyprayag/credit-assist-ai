"""Run the evals and save the scores (needs MongoDB, the indexed policy corpus and the LLM keys in .env).

    cd api
    python -m evals.run                     all evals
    python -m evals.run compiler            compiled eligibility rules vs the policy rule tables
    python -m evals.run router              router intents and typed button actions
    python -m evals.run compiler --fresh    compile the specs again in a temporary cache (LLM calls) instead
                                            of grading the specs already cached in .cache/specs

Each eval's run is saved in the MongoDB `eval_runs` collection (source "cli") and shown on the Admin Evals page,
which can also run one eval at a time (app/observability/evals.py). The exit code is 1 when an eval is below its
thresholds.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.observability.evals import save_run  # noqa: E402
from app.specs import compiler  # noqa: E402
from evals import compiler_rules, router_intents  # noqa: E402

EVALS = {"compiler": compiler_rules.run, "router": router_intents.run}


def report(result: dict) -> None:
    print(f"\n== {result['eval']}: {'PASS' if result['passed'] else 'FAIL'}")
    for key, value in result["scores"].items():
        print(f"   {key:<20} {value:<8} (threshold {result['thresholds'][key]})")
    for case in result["cases"]:
        if case.get("case"):
            print(f"   - {case['case']}" + (f": {case['error']}" if case.get("error") else ""))
        for failure in case["failures"]:
            print(f"       x {failure}")


async def main(names: list[str], fresh: bool) -> int:
    tmp = None
    if fresh:
        tmp = Path(tempfile.mkdtemp(prefix="eval-specs-"))
        compiler.CACHE_DIR = tmp  # compile from the corpus; the app's cached specs are left as they are
    results = []
    try:
        for n in names:
            started = datetime.now(timezone.utc)
            result = await EVALS[n]()
            results.append(result)
            report(result)
            print(f"   saved as {save_run(result, 'cli', started, fresh)} in eval_runs")
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Credit Assist evals.")
    parser.add_argument("evals", nargs="*", help=f"any of: {', '.join(EVALS)} (default: all)")
    parser.add_argument("--fresh", action="store_true", help="compile the specs again instead of using the cache")
    args = parser.parse_args()
    if unknown := [n for n in args.evals if n not in EVALS]:
        parser.error(f"unknown eval(s): {', '.join(unknown)}")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    sys.exit(asyncio.run(main(args.evals or list(EVALS), args.fresh)))
