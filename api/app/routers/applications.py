"""Submitted applications.

    POST /api/applications                         submit (Eligible or Refer only)
    GET  /api/applications                         counts and the latest applications (dashboard)
    GET  /api/applications/{application_no}        the full record, for the application view
    GET  /api/applications/{application_no}/pdf    the application as a PDF

Underwriters and Admins see every application; an RM sees only the ones they submitted.

On submit two documents are written:

    application_master     one per application: number, product, applicant, loan, decision, status
    application_lifecycle  the full record, keyed by the master's _id: every input, the documents
                           checklist, each document's extracted fields exactly as the RM saw them,
                           the eligibility report and the Policy Agent's steps, the policy rules the
                           LLM read (with quotes), and an event log for the approval stages

The eligibility result is not taken on trust: the server recomputes it from the same inputs
and rules (all figures in code) and refuses the submission unless it matches what the RM saw.
Uploaded files are not stored, only their names, sizes and types.
"""
import re
from datetime import datetime, timezone
from typing import Any, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.responses import Response
from pydantic import BaseModel, Field
from pymongo import ReturnDocument
from pymongo.collection import Collection

from app.agents.eligibility import EligibilityResult, assess
from app.agents.models import DocumentResult
from app.agents.policy_rules import cached_rules, fetch_rules
from app.config import settings
from app.db import get_db
from app.models.product import Product, ProductDocument
from app.routers.eligibility import DECISION_LABEL, bureau_record, product_and_pack
from app.routers.products import to_product
from app.routers.rag import get_pipeline
from app.security import CurrentUser, get_current_user
from app.services.application_pdf import render_application_pdf

router = APIRouter(prefix="/api/applications", tags=["applications"])

SUBMITTABLE = ("eligible", "refer")  # Refer goes to the approver with the checks to resolve
PREFIX = {"retail_home": "HL", "retail_pl": "PL", "msme_wc": "WC"}  # application number prefix by product
APPLICATION_NO = r"^[A-Z]{2}-\d{4}-\d{6}$"  # e.g. HL-2026-000001
REVIEWER_ROLES = ("Underwriter", "Admin")  # may open any application, besides the RM who submitted it


# ---------- request / response ----------
class FileInfo(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    size: int = Field(ge=0)
    type: str = Field(default="", max_length=100)


class AgentStep(BaseModel):
    id: str = Field(max_length=60)
    label: str = Field(max_length=200)
    status: Literal["running", "done", "error"]
    detail: str | None = Field(default=None, max_length=2000)
    ms: int | None = None


class SubmitRequest(BaseModel):
    product_code: str
    values: dict[str, Any] = Field(default_factory=dict)  # typed form values (no files)
    files: dict[str, list[FileInfo]] = Field(default_factory=dict)  # uploads per document slot
    documents: list[DocumentResult] = Field(default_factory=list, max_length=50)  # extraction results shown
    extraction_trace: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    eligibility: EligibilityResult  # the report the RM saw
    eligibility_steps: list[AgentStep] = Field(default_factory=list, max_length=100)


class Submitted(BaseModel):
    id: str
    application_no: str
    status: str
    decision: str
    created_at: datetime


# ---------- storage ----------
_indexed = False


def _collections() -> tuple[Collection, Collection]:
    global _indexed
    db = get_db()
    master, lifecycle = db[settings.application_master_collection], db[settings.application_lifecycle_collection]
    if not _indexed:
        master.create_index("application_no", unique=True)
        master.create_index([("created_by.username", 1), ("created_at", -1)])
        master.create_index([("created_at", -1)])
        lifecycle.create_index("application_id", unique=True)
        lifecycle.create_index("application_no", unique=True)
        _indexed = True
    return master, lifecycle


def _next_application_no(product_code: str, now: datetime) -> str:
    """HL-2026-000001: product prefix, year, and a per-product, per-year sequence (atomic)."""
    prefix = PREFIX.get(product_code, "AP")
    counter = get_db()[settings.counters_collection].find_one_and_update(
        {"_id": f"application_no:{prefix}:{now.year}"}, {"$inc": {"seq": 1}},
        upsert=True, return_document=ReturnDocument.AFTER,
    )
    return f"{prefix}-{now.year}-{counter['seq']:06d}"


# ---------- validation ----------
def _bad(message: str) -> HTTPException:
    return HTTPException(422, message)


def _text(values: dict[str, Any], key: str) -> str:
    v = values.get(key)
    return v.strip() if isinstance(v, str) else ""


def _check_form(product: Product, body: SubmitRequest) -> None:
    """The server's own check of what the form validates in the browser."""
    for f in [*product.applicant_fields, *product.loan_fields]:
        v = body.values.get(f.key)
        text = v.strip() if isinstance(v, str) else ("" if v is None else str(v))
        if not text:
            if f.required:
                raise _bad(f"{f.label} is required.")
            continue
        if f.max_length and len(text) > f.max_length:
            raise _bad(f"{f.label}: at most {f.max_length} characters.")
        if f.pattern and not re.fullmatch(f.pattern, text):
            raise _bad(f"{f.label}: {f.pattern_message or 'not in the expected format.'}")
        if f.type == "select" and text not in {o.value for o in f.options or []}:
            raise _bad(f"{f.label}: choose one of the options.")
    slots = {d.key: d for d in product.documents if d.type == "file"}
    for key, files in body.files.items():
        d = slots.get(key)
        if d is None:
            raise _bad(f"Unknown upload slot '{key}'.")
        if d.max_files and len(files) > d.max_files:
            raise _bad(f"{d.label}: at most {d.max_files} files.")
    missing = [d.label for d in slots.values() if d.required and not body.files.get(d.key)]
    if missing:
        raise _bad(f"Required documents missing: {', '.join(missing)}.")


def _verify_eligibility(product_code: str, body: SubmitRequest) -> tuple[EligibilityResult, Any]:
    """Recompute the result; it must match the report the RM saw. Returns (server result, rules)."""
    product, pack = product_and_pack(product_code)
    try:
        rules = cached_rules(pack) or fetch_rules(pack, get_pipeline())
    except Exception as e:
        raise HTTPException(502, "Could not re-check eligibility against the policy. Try again.") from e
    server = assess(product_code, product.get("name", product_code), pack, rules, body.documents, body.values,
                    bureau_record(body.values.get("pan")), cached=True)
    shown = body.eligibility
    same = (server.decision == shown.decision
            and [c.model_dump() for c in server.checks] == [c.model_dump() for c in shown.checks]
            and [f.model_dump() for f in server.figures] == [f.model_dump() for f in shown.figures])
    if not same:
        raise HTTPException(409, "The eligibility result has changed since it was shown (the policy rules, bureau "
                                 "data or date changed). Check eligibility again, then submit.")
    if server.decision not in SUBMITTABLE:
        raise HTTPException(409, f"Only an Eligible or Refer application can be submitted. Current result: "
                                 f"{DECISION_LABEL[server.decision]}.")
    return server, rules


# ---------- the lifecycle record ----------
def _display(f: ProductDocument, v: Any) -> str:
    if v is None or v == "":
        return ""
    if f.type == "select":
        return next((o.label for o in f.options or [] if o.value == v), str(v))
    if f.type == "boolean":
        return "Yes" if v is True else "No"
    if f.type == "number":
        try:
            n = float(v)
        except (TypeError, ValueError):
            return str(v)
        text = f"{n:,.0f}" if n.is_integer() else f"{n:,.2f}"
        if f.unit == "INR":
            text = _indian(n)
        return f"{text} {f.unit}" if f.unit else text
    return str(v)


def _indian(n: float) -> str:
    whole, frac = f"{abs(n):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    text = ",".join(groups + [tail]) if groups else tail
    return ("-" if n < 0 else "") + text + ("" if frac == "00" else f".{frac}")


def _inputs(product: Product, values: dict[str, Any]) -> list[dict[str, Any]]:
    fields = [*product.applicant_fields, *product.loan_fields, *(d for d in product.documents if d.type != "file")]
    return [{"key": f.key, "label": f.label, "group": f.group, "type": f.type, "unit": f.unit,
             "value": values.get(f.key), "display": _display(f, values.get(f.key))} for f in fields]


def _documents(product: Product, body: SubmitRequest) -> list[dict[str, Any]]:
    results = {d.key: d for d in body.documents}
    out = []
    for d in product.documents:
        files = [f.model_dump() for f in body.files.get(d.key, [])] if d.type == "file" else []
        value = None if d.type == "file" else body.values.get(d.key)
        provided = bool(files) if d.type == "file" else value not in (None, "", False)
        result = results.get(d.key)
        out.append({"key": d.key, "label": d.label, "group": d.group, "type": d.type, "required": d.required,
                    "provided": provided, "files": files, "value": value,
                    "extraction": result.model_dump() if result else None})
    return out


# ---------- endpoints ----------
@router.post("", response_model=Submitted, status_code=201)
def submit_application(body: SubmitRequest, user: CurrentUser = Depends(get_current_user)) -> Submitted:
    doc = get_db()[settings.products_collection].find_one({"_id": body.product_code, "active": True})
    if not doc:
        raise HTTPException(404, "Product not found.")
    product = to_product(doc)
    _check_form(product, body)
    server, rules = _verify_eligibility(body.product_code, body)

    master_col, lifecycle_col = _collections()
    now = datetime.now(timezone.utc)
    application_no = _next_application_no(body.product_code, now)
    master_id, lifecycle_id = ObjectId(), ObjectId()
    by = {"username": user.username, "name": user.name, "role": user.role}
    loan = {f.key: body.values.get(f.key) for f in product.loan_fields}

    master = {
        "_id": master_id,
        "application_no": application_no,
        "lifecycle_id": lifecycle_id,
        "product_code": body.product_code,
        "product_name": product.name,
        "applicant": {"name": _text(body.values, "applicant_name"), "phone": _text(body.values, "applicant_phone")},
        "loan": loan,
        "decision": server.decision,
        "eligibility_summary": server.summary,
        "status": "submitted",  # next: under_review -> approved / rejected / referred_back
        "created_by": by,
        "created_at": now,
        "updated_at": now,
    }
    lifecycle = {
        "_id": lifecycle_id,
        "application_id": master_id,  # primary key of the application_master document
        "application_no": application_no,
        "product": {"code": body.product_code, "name": product.name},
        "created_by": by,
        "created_at": now,
        "updated_at": now,
        "inputs": _inputs(product, body.values),
        "documents": _documents(product, body),
        "extraction_trace": body.extraction_trace,
        "eligibility": body.eligibility.model_dump(),  # exactly as shown; verified against the recomputed result
        "eligibility_steps": [s.model_dump() for s in body.eligibility_steps],
        "policy_rules": rules.model_dump(),  # what the LLM read from the policy, with quotes and chunk ids
        "events": [{"at": now, "by": by, "action": "submitted",
                    "detail": f"Submitted with eligibility result {DECISION_LABEL[server.decision]}."}],
    }
    master_col.insert_one(master)
    try:
        lifecycle_col.insert_one(lifecycle)
    except Exception as e:
        master_col.delete_one({"_id": master_id})  # never leave a master without its record
        raise HTTPException(500, "Could not save the application. Try again.") from e
    return Submitted(id=str(master_id), application_no=application_no, status="submitted",
                     decision=server.decision, created_at=now)


def _scope(user: CurrentUser) -> dict[str, Any]:
    """Underwriters and Admins see every application; an RM only their own."""
    return {} if user.role in REVIEWER_ROLES else {"created_by.username": user.username}


def _json(value: Any) -> Any:
    """Mongo values for the API: ObjectId as text, datetimes as UTC (Mongo returns them without a zone)."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()
    if isinstance(value, dict):
        return {k: _json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json(v) for v in value]
    return value


def _record(application_no: str, user: CurrentUser) -> dict[str, Any]:
    """The lifecycle record, if this user may see it (404 otherwise, whether or not it exists)."""
    _, lifecycle_col = _collections()
    record = lifecycle_col.find_one({"application_no": application_no})
    if not record or not (record["created_by"]["username"] == user.username or user.role in REVIEWER_ROLES):
        raise HTTPException(404, "Application not found.")
    return record


class ApplicationRow(BaseModel):
    application_no: str
    applicant_name: str
    product_name: str
    loan_amount: float | None
    loan_tenure_years: float | None
    decision: str
    status: str
    created_at: datetime
    created_by: str


class ApplicationCounts(BaseModel):
    total: int
    awaiting_review: int  # submitted, not yet taken up by an underwriter
    approved: int
    eligible: int
    refer: int
    today: int  # submitted since midnight UTC


class ApplicationList(BaseModel):
    counts: ApplicationCounts
    items: list[ApplicationRow]  # newest first
    limit: int


LIST_LIMIT = 200


def _number(v: Any) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


@router.get("", response_model=ApplicationList)
def list_applications(user: CurrentUser = Depends(get_current_user)) -> ApplicationList:
    """Counts and the latest applications (all of them for Underwriters and Admins)."""
    master_col, _ = _collections()
    scope = _scope(user)
    midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    groups = list(master_col.aggregate([
        {"$match": scope},
        {"$group": {"_id": {"decision": "$decision", "status": "$status"}, "n": {"$sum": 1},
                    "today": {"$sum": {"$cond": [{"$gte": ["$created_at", midnight]}, 1, 0]}}}},
    ]))

    def count(**where: str) -> int:
        return sum(g["n"] for g in groups if all(g["_id"].get(k) == v for k, v in where.items()))

    counts = ApplicationCounts(total=count(), awaiting_review=count(status="submitted"), approved=count(status="approved"),
                               eligible=count(decision="eligible"), refer=count(decision="refer"),
                               today=sum(g["today"] for g in groups))
    docs = master_col.find(scope, {"application_no": 1, "applicant": 1, "product_name": 1, "loan": 1, "decision": 1,
                                   "status": 1, "created_at": 1, "created_by": 1}).sort("created_at", -1).limit(LIST_LIMIT)
    items = [ApplicationRow(
        application_no=d["application_no"], applicant_name=(d.get("applicant") or {}).get("name", ""),
        product_name=d.get("product_name", ""), loan_amount=_number((d.get("loan") or {}).get("loan_amount")),
        loan_tenure_years=_number((d.get("loan") or {}).get("loan_tenure_years")), decision=d.get("decision", ""),
        status=d.get("status", ""), created_at=d["created_at"].replace(tzinfo=d["created_at"].tzinfo or timezone.utc),
        created_by=(d.get("created_by") or {}).get("name", ""),
    ) for d in docs]
    return ApplicationList(counts=counts, items=items, limit=LIST_LIMIT)


@router.get("/{application_no}")
def get_application(application_no: str = Path(pattern=APPLICATION_NO),
                    user: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
    """The full application record, as the RM saw it, plus its current status."""
    record = _record(application_no, user)
    master_col, _ = _collections()
    master = master_col.find_one({"_id": record["application_id"]}, {"status": 1, "decision": 1, "applicant": 1, "loan": 1}) or {}
    out = {k: v for k, v in record.items() if k != "policy_rules"}  # the rules are summarised in eligibility.rules
    out.update(status=master.get("status", "submitted"), decision=master.get("decision", record["eligibility"]["decision"]),
               applicant=master.get("applicant", {}))
    return _json(out)


@router.get("/{application_no}/pdf")
def application_pdf(application_no: str = Path(pattern=APPLICATION_NO),
                    user: CurrentUser = Depends(get_current_user)) -> Response:
    record = _record(application_no, user)
    pdf = render_application_pdf(record)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="Credit-Assist-Application-{application_no}.pdf"'})
