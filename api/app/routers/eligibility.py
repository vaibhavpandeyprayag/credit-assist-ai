"""POST /api/eligibility/{product_code}: check an application against the bank's policy rules.

Body (JSON):
    values         typed form values, e.g. {"loan_amount": "4000000", "loan_tenure_years": "20", "pan": "..."}
    documents      the Document Agent results from POST /api/extraction (one per document)
    refresh_rules  re-fetch the rules from the policy chunks instead of using the cache

Streams newline-delimited JSON events while the Policy Agent works:
    {"type": "step", "id", "label", "status": "running"|"done"|"error", "detail", "ms"}   progress
    {"type": "result", "result": {...}}                                                  EligibilityResult
    {"type": "error", "message": ...}                                                    the run stopped

The rules are fetched from the indexed policy passages (app/agents/policy_rules.py) and
applied in code (app/agents/eligibility.py).

Extraction results are not stored on the server before submission, so the client sends back
what the extraction run returned; the check is only as trustworthy as that input.
"""
import json
import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agents.eligibility import assess
from app.agents.models import DocumentResult
from app.agents.policy_rules import HOME_LOAN, RulePack, Steps, fetch_rules_steps
from app.config import settings
from app.db import get_db
from app.routers.rag import get_pipeline
from app.security import get_current_user

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/eligibility", tags=["eligibility"], dependencies=[Depends(get_current_user)])

PACKS: dict[str, RulePack] = {"retail_home": HOME_LOAN}
BUREAU_COLLECTION = "external_data"  # mock bureau / registry data, keyed by PAN (see DB_LOOKUPS)
DECISION_LABEL = {"eligible": "Eligible", "refer": "Refer", "not_eligible": "Not eligible"}


class EligibilityRequest(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    documents: list[DocumentResult] = Field(default_factory=list, max_length=50)
    refresh_rules: bool = False


def bureau_record(pan: Any) -> dict[str, Any] | None:
    if not isinstance(pan, str) or not pan.strip():
        return None
    try:
        return get_db()[BUREAU_COLLECTION].find_one({"pan": pan.strip().upper()}, {"_id": 0})
    except Exception:
        log.exception("Bureau lookup failed")
        return None


def product_and_pack(product_code: str) -> tuple[dict[str, Any], RulePack]:
    """The active product and its rule pack, or a 404."""
    product = get_db()[settings.products_collection].find_one({"_id": product_code, "active": True}, {"name": 1})
    if not product:
        raise HTTPException(404, "Product not found.")
    pack = PACKS.get(product_code)
    if not pack:
        raise HTTPException(404, "Eligibility rules are not configured for this product yet.")
    return product, pack


def _line(event: dict[str, Any]) -> str:
    return json.dumps(event, default=str) + "\n"


@router.post("/{product_code}")
def check_eligibility(product_code: str, body: EligibilityRequest) -> StreamingResponse:
    product, pack = product_and_pack(product_code)

    def events():
        steps = Steps()
        started = time.time()
        try:
            rules = None
            for event in fetch_rules_steps(pack, get_pipeline(), body.refresh_rules, steps):
                if event["type"] == "rules":
                    rules = event["rules"]
                else:
                    yield _line(event)

            label = "Looking up the bureau record"
            yield _line(steps.start("bureau", label))
            bureau = bureau_record(body.values.get("pan"))
            yield _line(steps.end("bureau", label, "Bureau record found." if bureau
                                  else "No bureau record for this PAN: bureau checks will be referred."))

            label = "Applying the rules to the application"
            yield _line(steps.start("engine", label, "Age, income, FOIR, LTV, stress test, bureau and title."))
            result = assess(product_code, product.get("name", product_code), pack, rules, body.documents,
                            body.values, bureau, cached=rules.fetched_at < started)
            count = {s: sum(c.status == s for c in result.checks) for s in ("pass", "refer", "fail")}
            yield _line(steps.end("engine", label, f"{len(result.checks)} checks computed in code: {count['pass']} pass, "
                                                   f"{count['refer']} refer, {count['fail']} fail."))
            yield _line(steps.end("decision", f"Decision: {DECISION_LABEL[result.decision]}", result.summary))
            yield _line({"type": "result", "result": result.model_dump()})
        except LookupError as e:
            for event in steps.fail_running(str(e)):
                yield _line(event)
            yield _line({"type": "error", "message": str(e)})
        except Exception:
            log.exception("Eligibility check failed for %s", product_code)
            for event in steps.fail_running("Stopped by an error."):
                yield _line(event)
            yield _line({"type": "error", "message": "Could not check eligibility against the policy. Try again."})

    return StreamingResponse(events(), media_type="application/x-ndjson")
