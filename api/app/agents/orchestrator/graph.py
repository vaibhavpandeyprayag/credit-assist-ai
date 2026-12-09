"""The orchestrator: a LangGraph graph run once per user turn. It owns the state and every transition.

    START -> router -> qna | product | category | details | requirements | documents | extract
                       | eligibility | confirm | edit | submit | other -> ... -> END

Each node either consumes the user's answer and moves on (setting `next`), or asks for input and ends
the turn. Agents are called only from here; numbers shown come from code, never from the LLM.
"""
from __future__ import annotations

import asyncio
import functools
import logging
import uuid
from typing import Any, Awaitable, Callable

from langgraph.graph import END, START, StateGraph

from app import llm
from app.agents.classification import agent as classification
from app.agents.eligibility import agent as eligibility
from app.agents.extraction import agent as extraction
from app.agents.intake import agent as intake
from app.agents.orchestrator import router, ui
from app.agents.orchestrator.state import AppState, Turn, new_application
from app.agents.qna import agent as qna
from app.agents.qna.schemas import QnaResult, QnaToken
from app.config import settings
from app.services import application, external_data, face_match, files
from app.services.formatting import display, inr
from app.specs import compiler, expr
from app.specs.expr import UNKNOWN
from app.specs.models import ApplicationDetail, FieldSpec, ProductSpec

log = logging.getLogger(__name__)

NODES = ["router", "qna", "product", "category", "details", "requirements", "documents", "extract",
         "eligibility", "confirm", "edit", "submit", "other"]
CONSUMED = Turn(consumed=True)
MAX_BUTTONS = 4  # more options than this are listed in the question and typed in the chat box


# ---------- helpers ----------
def node(fn: Callable[[AppState], Awaitable[dict[str, Any]]]) -> Callable[[AppState], Awaitable[dict[str, Any]]]:
    """Friendly errors: an LLM failure (after its one retry) or an unexpected error ends the turn with a
    one-sentence message and the step unchanged, so the customer can try again."""
    @functools.wraps(fn)
    async def wrapper(state: AppState) -> dict[str, Any]:
        try:
            return await fn(state)
        except llm.LLMError:
            log.exception("LLM failure in %s", fn.__name__)
            ui.error("Our assistant service did not respond just now. Please send your last message again.")
        except Exception:
            log.exception("Error in %s", fn.__name__)
            ui.error("Something went wrong on our side. Please try that again.")
        return {"next": None, "turn": CONSUMED}
    return wrapper


async def spec_of(state: AppState) -> ProductSpec:
    spec = await compiler.compile_spec(state.product["product_id"], state.category)
    if spec is None:
        raise RuntimeError("spec not available")
    return spec


def detail_by_key(spec: ProductSpec, key: str | None) -> ApplicationDetail | None:
    return next((d for d in spec.details if d.key == key), None)


def askable(spec: ProductSpec, collected: dict[str, Any]) -> list[ApplicationDetail]:
    """Details in policy order whose asked_when is not false (Unknown -> asked)."""
    out = []
    for d in spec.details:
        v = expr.evaluate(d.asked_when, collected)
        if v is UNKNOWN or v is True:
            out.append(d)
    return out


def open_details(spec: ProductSpec, collected: dict[str, Any]) -> list[ApplicationDetail]:
    return [d for d in askable(spec, collected) if d.key not in collected]


def field_specs(spec: ProductSpec) -> dict[str, tuple[FieldSpec, str]]:
    return {f.key: (f, d.doc_id) for d in spec.documents for f in d.fields}


def rule_keys(spec: ProductSpec) -> set[str]:
    """Keys an eligibility rule reads, directly or through metrics."""
    return compiler.used_keys(spec.rules, [], spec.metrics, [], [])


def history_add(state: AppState, role: str, text: str) -> list[dict[str, str]]:
    return [*state.history, {"role": role, "text": text}][-20:]


def detail_widget(d: ApplicationDetail) -> dict[str, Any]:
    if d.type == "enum" and len(d.allowed_values) <= MAX_BUTTONS:
        return ui.buttons([(v, {"type": "answer_detail", "key": d.key, "value": v}) for v in d.allowed_values])
    if d.type == "enum":
        return {"type": "input", "input_type": "select", "key": d.key, "label": d.question,
                "options": d.allowed_values, "action": "answer_detail"}
    kind = {"integer": "number", "number": "number", "amount": "number", "date": "date"}.get(d.type, "text")
    return {"type": "input", "input_type": kind, "key": d.key, "label": d.question, "action": "answer_detail",
            "min": d.min_value, "max": d.max_value, "integer": d.type == "integer",
            "unit": "₹" if d.type == "amount" else None,
            "placeholder": "e.g. 25 lakh" if d.type == "amount" else ("DD-MM-YYYY" if d.type == "date" else "")}


# ---------- router ----------
@node
async def route_node(state: AppState) -> dict[str, Any]:
    action, message = state.turn.action, (state.turn.message or "").strip()
    text = (action or {}).get("label") or message
    update: dict[str, Any] = {"history": history_add(state, "user", text) if text else state.history}
    update["route"] = await router.route(state)
    # At a step with buttons, a typed message can do what a button does ("submit it", "looks right").
    step = state.pending_step or ""
    if message and not action and step in TYPED_ACTIONS and update["route"] == router.STEP_NODE.get(step):
        typed = await action_from_text(state, message)
        if typed:
            update["turn"] = Turn(action=typed)
            update["route"] = router.ACTION_NODE[typed["type"]]
    return update


# The buttons each step offers, as actions a typed message may stand for.
TYPED_ACTIONS: dict[str, list[str]] = {
    "confirm_details": ["confirm_details", "change_details"],
    "documents": ["continue_documents", "assign"],
    "extract": ["confirm_fields"],
    "eligibility": ["answer_detail", "edit_detail", "edit"],
    "confirm": ["submit", "edit", "answer_detail"],
    "edit_details": ["save_details", "answer_detail"],
}


def _typed_context(spec: ProductSpec, state: AppState) -> str:
    """What the model may refer to: the details, and at the document steps the files and values."""
    step = state.pending_step
    lines = ["APPLICATION DETAILS (key: question = current answer)"]
    for d in askable(spec, state.collected_details):
        if d.key in spec.implied:
            continue
        options = f" [options: {', '.join(d.allowed_values)}]" if d.allowed_values else ""
        lines.append(f"- {d.key}: {d.question}{options} = {intake.display(d, state.collected_details.get(d.key))}")
    if step == "confirm_details" and state.proposed_details:
        lines.append("ANSWERS JUST LISTED FOR CONFIRMATION")
        for key, value in state.proposed_details.items():
            d = detail_by_key(spec, key)
            lines.append(f"- {key}: {intake.display(d, value) if d else value}")
    if step == "documents":
        lines.append("DOCUMENT TYPES (doc_id: name)")
        lines += [f"- {d.doc_id}: {d.name}" for d in spec.documents]
        lines.append("UPLOADED FILE PARTS (file_id / segment: file name, pages -> current doc_id)")
        lines += [f"- {a['file_id']} / {a['segment']}: {a['file_name']}, pages {a.get('pages')} -> "
                  f"{a.get('doc_id') or 'unassigned'}" for a in state.assignments]
    if step == "extract":
        fspecs = field_specs(spec)
        lines.append("VALUES READ FROM DOCUMENTS (key: field = value)")
        for key, fact in state.extracted_facts.items():
            if key in fspecs:
                v = fact.get("value")
                lines.append(f"- {key}: {fspecs[key][0].description} = {display(key, v) if v is not None else 'Not found'}")
    return "\n".join(lines)


def _checked_action(spec: ProductSpec, state: AppState, data: dict[str, Any], label: str) -> dict[str, Any] | None:
    """The typed action as the matching button would send it, or None if it refers to anything unknown."""
    kind = data["action"]
    details = {d.key for d in askable(spec, state.collected_details) if d.key not in spec.implied}
    pairs = {p["key"]: p["value"] for p in data.get("values") or [] if p.get("key")}
    base = {"type": kind, "label": label}
    if kind in ("confirm_details", "change_details", "continue_documents", "submit"):
        return base
    if kind == "edit":
        return {**base, "step": data.get("step") if data.get("step") in router.EDIT_STEPS else "choose"}
    if kind == "edit_detail":
        return {**base, "key": data["key"]} if data.get("key") in details else None
    if kind == "answer_detail":
        ok = data.get("key") in details and data.get("value") not in (None, "")
        return {**base, "key": data["key"], "value": data["value"]} if ok else None
    if kind == "save_details":
        values = {k: v for k, v in pairs.items() if k in details}
        return {**base, "values": values} if values else None
    if kind == "confirm_fields":
        fields = field_specs(spec)
        values = {k: v for k, v in pairs.items() if k in fields}
        # Typed corrections are shown again for a final look; a plain "looks right" confirms at once.
        return {**base, "values": values, "review": bool(values)}
    if kind == "assign":
        part = next((a for a in state.assignments
                     if a["file_id"] == data.get("file_id") and a["segment"] == data.get("segment")), None)
        known = data.get("doc_id") in {d.doc_id for d in spec.documents}
        return {**base, "file_id": part["file_id"], "segment": part["segment"], "doc_id": data["doc_id"]} \
            if part and known else None
    return None


async def action_from_text(state: AppState, message: str) -> dict[str, Any] | None:
    spec = await spec_of(state)
    step = state.pending_step or ""
    data = await router.typed_action(step, message, _typed_context(spec, state), TYPED_ACTIONS[step])
    return _checked_action(spec, state, data, message) if data else None


def after_router(state: AppState) -> str:
    return state.route or "other"


def follow(state: AppState) -> str:
    return state.next or END


# ---------- QnA ----------
@node
async def qna_node(state: AppState) -> dict[str, Any]:
    question = (state.turn.message or (state.turn.action or {}).get("question") or "").strip()
    ui.message()
    async for event in qna.answer(question, state.history[:-1]):
        if isinstance(event, QnaToken):
            ui.token(event.text)
        elif isinstance(event, QnaResult):
            if not event.found:
                ui.token(event.answer)
            else:
                w = ui.why([c.model_dump() for c in event.citations])
                if w:
                    ui._emit("why", w)
    # QnA never changes application state; an application in progress is re-prompted at the same step.
    nxt = router.STEP_NODE.get(state.pending_step or "") if state.in_progress else None
    return {"turn": CONSUMED, "next": nxt}


# ---------- product and category ----------
@node
async def product_node(state: AppState) -> dict[str, Any]:
    message, action = state.answer()
    update: dict[str, Any] = {}
    products = await compiler.list_products()
    if not products:
        ui.say("I can't find any loan products in our policy documents right now. Please contact your nearest branch.")
        return {"turn": CONSUMED, "next": None}
    if (action or {}).get("type") == "start_application" or (message and state.pending_step != "product"):
        update.update(new_application(state))  # a new application (also after a submitted one)
        update["request_text"] = message or ""
    chosen = None
    if action and action.get("type") == "select_product":
        chosen = next((p for p in products if p.product_id == action.get("product_id")), None)
    elif message:
        chosen = await intake.pick_product(message, products)
    if chosen is None:
        ui.say("Which loan would you like to apply for?")
        ui.block(ui.buttons([(p.name, {"type": "select_product", "product_id": p.product_id}) for p in products]))
        return {**update, "pending_step": "product", "turn": CONSUMED, "next": None}
    return {**update, "product": chosen.model_dump(), "category": None, "pending_step": "category",
            "turn": Turn(message=update.get("request_text", state.request_text) or None, consumed=False),
            "next": "category"}


@node
async def category_node(state: AppState) -> dict[str, Any]:
    message, action = state.answer()
    product = state.product
    categories = await compiler.list_categories(product["product_id"])
    if not categories:
        ui.say(f"I can't find the applicant categories for {product['name']} in our policy. "
               "This product cannot be processed yet; please contact your nearest branch.")
        return {"pending_step": None, "turn": CONSUMED, "next": None}
    chosen = None
    if action and action.get("type") == "select_category":
        chosen = next((c for c in categories if c.name == action.get("category")), None)
    elif message or len(categories) == 1:
        chosen = await intake.pick_category(message or "", categories)
    if chosen is None:
        ui.say(f"Which of these describes you best for the {product['name']}?")
        ui.block(ui.buttons([(c.name, {"type": "select_category", "category": c.name}) for c in categories]))
        return {"pending_step": "category", "turn": CONSUMED, "next": None}

    ui.say(f"Thanks. I'm reading the {product['name']} policy for {chosen.name} applicants. "
           "This can take a minute the first time.")
    status_id = f"policy-{uuid.uuid4().hex[:12]}"
    ui.status(status_id, "Reading the policy", "busy")
    try:
        spec = await compiler.compile_spec(product["product_id"], chosen.name)
    except Exception:
        ui.status(status_id, "Couldn't read the policy", "error")
        raise
    if spec is None or not spec.documents or not spec.rules:
        ui.status(status_id, "Couldn't load the policy", "error")
        missing = "required documents" if spec is not None and not spec.documents else "eligibility rules"
        ui.say(f"I couldn't find the {missing} for {product['name']} ({chosen.name}) in our policy documents, so "
               "this product cannot be processed here yet. Please contact your nearest branch.")
        return {"pending_step": None, "turn": CONSUMED, "next": None}
    if not external_data.exists():
        try:
            if await external_data.create_initial(spec.external_fields):
                log.warning("Created fixtures/external_data.json from the compiled external fields; review it.")
        except llm.LLMError:
            log.exception("Could not create the external data fixtures")
    ui.status(status_id, "Policy loaded", "done")
    collected = {**state.collected_details, **spec.implied}
    return {"category": chosen.name, "collected_details": collected, "pending_step": "details",
            "turn": CONSUMED, "next": "details"}


# ---------- details ----------
def ask_detail(spec: ProductSpec, d: ApplicationDetail, note: str = "") -> None:
    text = (note + " " if note else "") + d.question
    few_options = d.type == "enum" and len(d.allowed_values) <= MAX_BUTTONS
    if d.type == "enum" and not few_options:
        text += " (" + ", ".join(d.allowed_values) + ")"
    ui.say(text, why=ui.why([spec.citation(d.source_chunk_id)]))
    if few_options:  # a few choices: buttons; anything else is answered in the chat box
        ui.block(detail_widget(d))


@node
async def details_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    message, action = state.answer()
    collected = dict(state.collected_details)
    proposed = dict(state.proposed_details)
    current = detail_by_key(spec, state.pending_detail)
    note = ""
    atype = (action or {}).get("type")

    if atype == "edit_detail":
        collected.pop(action.get("key"), None)
        current = detail_by_key(spec, action.get("key"))
    elif atype == "answer_detail":
        d = detail_by_key(spec, action.get("key"))
        if d:
            ok, value, err = intake.validate(d, action.get("value"))
            if ok:
                collected[d.key] = value
            else:
                note, current = err, d
    elif atype == "confirm_details":
        collected.update(proposed)
        proposed = {}
    elif atype == "change_details":
        proposed = {}
        note = "No problem, let's take them one at a time."
    elif message and state.pending_step in ("details", "confirm_details"):
        note, current = await _take_text_answer(spec, message, collected, proposed, current)

    if proposed and atype not in ("confirm_details", "change_details"):
        return {**_confirm_proposed(spec, proposed, collected), "eligibility_result": None}

    remaining = open_details(spec, collected)
    if note and current and current.key not in collected:
        nxt = current
    else:
        nxt = remaining[0] if remaining else None
    # Any change to the details makes an earlier eligibility result stale.
    if nxt is None:
        return {"collected_details": collected, "proposed_details": {}, "pending_detail": None, "turn": CONSUMED,
                "eligibility_result": None, "next": "requirements"}
    ask_detail(spec, nxt, note)
    return {"collected_details": collected, "proposed_details": proposed, "pending_detail": nxt.key,
            "pending_step": "details", "eligibility_result": None, "turn": CONSUMED, "next": None}


async def _take_text_answer(spec: ProductSpec, message: str, collected: dict[str, Any], proposed: dict[str, Any],
                            current: ApplicationDetail | None) -> tuple[str, ApplicationDetail | None]:
    """A typed answer: one short value for the current question, or several answers in one message."""
    if current and len(message.split()) <= 3:
        ok, value, _ = intake.validate(current, message)
        if ok:
            collected[current.key] = value
            return "", current
    open_ = open_details(spec, collected)
    if not open_:
        return "", current
    raw = await intake.parse_answers(message, open_, current or open_[0])
    good: dict[str, Any] = {}
    problems: list[str] = []
    for key, value in raw.items():
        d = detail_by_key(spec, key)
        ok, v, err = intake.validate(d, value)
        if ok:
            good[key] = v
        else:
            problems.append(f"{d.question} {err}")
    if len(good) > 1:
        proposed.update(good)
        return "", current
    if good:
        collected.update(good)
        return (problems[0] if problems else ""), current
    if problems:
        return problems[0], current
    return "I didn't catch that.", current


def _confirm_proposed(spec: ProductSpec, proposed: dict[str, Any], collected: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for key, value in proposed.items():
        d = detail_by_key(spec, key)
        rows.append([d.question if d else key, intake.display(d, value) if d else str(value)])
    ui.say("I picked up these answers. Are they right?")
    ui.block({"type": "table", "columns": ["Question", "Your answer"], "rows": rows})
    ui.block(ui.buttons([("Yes, that's right", {"type": "confirm_details"}),
                         ("No, ask me one by one", {"type": "change_details"})]))
    return {"collected_details": collected, "proposed_details": proposed, "pending_step": "confirm_details",
            "turn": CONSUMED, "next": None}


# ---------- requirements and documents ----------
def required_documents(spec: ProductSpec, collected: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for d in spec.documents:
        cond = expr.evaluate(d.condition, collected)
        if cond is False:
            continue
        everyone = any(x.lower().startswith("all") for x in d.required_for)
        if d.condition.strip().lower() != "true":
            reason = "Needed because of your answers"
        else:
            reason = "Needed for all applicants" if everyone else f"Needed for {spec.category.name} applicants"
        out.append({"doc_id": d.doc_id, "name": d.name, "reason": reason, "validity": d.validity,
                    "citation": spec.citation(d.source_chunk_id)})
    return out


def missing_documents(state: AppState, required: list[dict[str, Any]]) -> list[dict[str, Any]]:
    assigned = {a["doc_id"] for a in state.assignments if a.get("doc_id")}
    return [d for d in required if d["doc_id"] not in assigned]


def upload_block() -> dict[str, Any]:
    return {"type": "upload", "accept": files.accepted_types(), "multiple": True, "max_mb": files.MAX_FILE_MB}


@node
async def requirements_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    required = required_documents(spec, state.collected_details)
    state_docs = state.model_copy(update={"required_documents": required})
    if state.extracted_facts and not missing_documents(state_docs, required):
        return {"required_documents": required, "turn": CONSUMED, "next": "eligibility"}
    ui.say("Thanks, that's all I need to ask. Please upload these documents; you can add several files at once.")
    ui.block({"type": "table", "columns": ["Document", "Why it's needed", "Validity"],
              "rows": [[d["name"], d["reason"], d["validity"]] for d in required],
              "why": ui.why([d["citation"] for d in required], [d["doc_id"] for d in required])})
    ui.block(upload_block())
    return {"required_documents": required, "pending_step": "documents", "turn": CONSUMED, "next": None}


def show_documents(spec: ProductSpec, state: AppState, required: list[dict[str, Any]], note: str = "") -> None:
    missing = missing_documents(state, required)
    done = len(required) - len(missing)
    if note:
        ui.say(note)
    elif missing:
        ui.say(f"Here is what I found. Still needed: {', '.join(d['name'] for d in missing)}.")
    else:
        ui.say("All the required documents are here. Check the assignments, then continue.")
    if state.assignments:
        ui.block({"type": "assignments", "files": state.assignments,
                  "documents": [{"doc_id": d.doc_id, "name": d.name} for d in spec.documents],
                  "threshold": settings.classify_confidence})
    ui.block({"type": "progress", "label": "Required documents", "done": done, "total": len(required),
              "items": [{"label": d["name"], "done": d not in missing} for d in required]})
    if missing:
        ui.block(upload_block())
    else:
        ui.block(ui.buttons([("Continue", {"type": "continue_documents"})]))


@node
async def documents_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    message, action = state.answer()
    required = state.required_documents or required_documents(spec, state.collected_details)
    atype = (action or {}).get("type")
    uploaded, assignments = list(state.uploaded_files), [dict(a) for a in state.assignments]
    note = ""

    if atype == "files_uploaded":
        known = {f["file_id"] for f in uploaded}
        records = [r for r in await asyncio.gather(*(asyncio.to_thread(files.get, fid, state.session_id)
                                                     for fid in action.get("file_ids", []) if fid not in known)) if r]
        results = await asyncio.gather(*(classification.classify(r, spec.documents) for r in records),
                                       return_exceptions=True)
        failed = []
        for r, segs in zip(records, results):
            uploaded.append(files.public(r))
            if isinstance(segs, Exception):
                log.warning("Classification failed for %s: %s", r["name"], segs)
                failed.append(r["name"])
                segs = [{"segment": 0, "pages": list(range(1, r["pages_read"] + 1)), "suggested": None,
                         "confidence": None, "doc_id": None, "by": None}]
            for s in segs:
                assignments.append({"file_id": r["_id"], "file_name": r["name"], **s})
        if failed:
            note = (f"I couldn't sort {', '.join(failed)} automatically. "
                    "Please pick the document type for it below.")
    elif atype == "assign":
        for a in assignments:
            if a["file_id"] == action.get("file_id") and a["segment"] == action.get("segment"):
                doc_id = action.get("doc_id") or None
                a["doc_id"] = doc_id if doc_id in {d.doc_id for d in spec.documents} else None
                a["by"] = "user" if a["doc_id"] else None
    elif atype == "continue_documents" or message:
        new_state = state.model_copy(update={"assignments": assignments})
        missing = missing_documents(new_state, required)
        if missing:
            names = ", ".join(d["name"] for d in missing)
            ui.say(f"I still need: {names}. The policy requires {'it' if len(missing) == 1 else 'them'} for your "
                   "application, so this step can't be skipped.",
                   why=ui.why([d["citation"] for d in missing], [d["doc_id"] for d in missing]))
            ui.block({"type": "progress", "label": "Required documents", "done": len(required) - len(missing),
                      "total": len(required), "items": [{"label": d["name"], "done": d not in missing}
                                                        for d in required]})
            ui.block(upload_block())
            return {"required_documents": required, "turn": CONSUMED, "next": None}
        return {"required_documents": required, "extracted_facts": {}, "face_match": None,
                "eligibility_result": None, "pending_step": "extract", "turn": CONSUMED, "next": "extract"}

    new_state = state.model_copy(update={"assignments": assignments})
    show_documents(spec, new_state, required, note)
    return {"uploaded_files": uploaded, "assignments": assignments, "required_documents": required,
            "pending_step": "documents", "turn": CONSUMED, "next": None}


# ---------- extraction and verification ----------
def _parse_field(f: FieldSpec, raw: Any) -> tuple[bool, Any]:
    if raw is None or str(raw).strip() == "":
        return True, None
    if f.type in ("amount", "number", "integer"):
        v = intake.parse_number(raw)
        if v is None:
            return False, None
        return True, int(v) if f.type == "integer" else v
    if f.type == "date":
        v = intake.parse_date(raw)
        return (v is not None), v
    if f.type == "enum" and f.allowed_values:
        match = next((o for o in f.allowed_values if o.casefold() == str(raw).strip().casefold()), None)
        return (match is not None), match
    return True, str(raw).strip()


def verification_table(spec: ProductSpec, facts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    needed = rule_keys(spec) | {k for c in spec.cross_checks for k in c.fields}
    docs = {d.doc_id: d.name for d in spec.documents}
    rows = []
    for d in spec.documents:
        for f in d.fields:
            fact = facts.get(f.key)
            if fact is None or fact.get("doc_id") != d.doc_id or face_match.is_photo_key(f.key):
                continue  # the photo match is computed from the documents, not read or typed
            value = fact.get("value")
            low = value is None or (fact.get("confidence") or 0) < settings.extract_confidence
            sensitive = display(f.key, value) != (str(value) if value is not None else "-") and isinstance(value, str)
            rows.append({
                "key": f.key, "label": f.description, "document": docs.get(d.doc_id, d.doc_id),
                # Where the field is defined: the bank policy document and its page (from the field's citation).
                "policy": spec.citation(f.source_chunk_id),
                "page": fact.get("source_page"),  # the page of the uploaded document the value was read from
                "value": None if sensitive else value,
                "display": display(f.key, value) if value is not None else "Not found",
                "missing": value is None,  # only missing values get an input box in the chat
                "confidence": fact.get("confidence"), "editable": True, "flagged": low or f.key in needed,
                "low_confidence": low, "note": fact.get("note"), "masked": sensitive,
                "input_type": "number" if f.type in ("amount", "number", "integer") else
                ("date" if f.type == "date" else ("select" if f.type == "enum" and f.allowed_values else "text")),
                "options": f.allowed_values or None,
            })
    return {"type": "editable_table", "id": "verification",
            # Rows are in the order of the required documents; the chat groups them under each document's name.
            "columns": ["Field", "Value (confidence)", "Source (policy document, page)"], "rows": rows,
            "submit": {"label": "Confirm", "action": "confirm_fields"}, "threshold": settings.extract_confidence}


@node
async def extract_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    message, action = state.answer()
    atype = (action or {}).get("type")
    facts = {k: dict(v) for k, v in state.extracted_facts.items()}
    fspecs = field_specs(spec)

    if message and facts and atype != "confirm_fields":
        # A typed message that is neither a confirmation nor a correction (see action_from_text).
        ui.say("Please confirm these values, or tell me which one to change (for example: the date of birth "
               "is 20-06-2000).")
        ui.block(verification_table(spec, facts))
        return {"turn": CONSUMED, "next": None}

    if atype == "confirm_fields":
        bad = []
        for key, raw in ((action or {}).get("values") or {}).items():
            if key not in fspecs:
                continue
            ok, value = _parse_field(fspecs[key][0], raw)
            if not ok:
                bad.append(fspecs[key][0].description)
                continue
            fact = facts.setdefault(key, {"doc_id": fspecs[key][1]})
            if value != fact.get("value"):
                fact.update({"value": value, "confidence": 1.0, "method": "user", "confirmed": True})
        if bad:
            ui.say(f"Please check {', '.join(bad)}: the value doesn't look right.")
            ui.block(verification_table(spec, facts))
            return {"extracted_facts": facts, "turn": CONSUMED, "next": None}
        if action.get("review"):
            changed = [fspecs[k][0].description for k in action.get("values", {}) if k in fspecs]
            ui.say(f"Updated: {', '.join(changed)}. Confirm the values, or tell me what else to change.")
            ui.block(verification_table(spec, facts))
            return {"extracted_facts": facts, "eligibility_result": None, "turn": CONSUMED, "next": None}
        for f in facts.values():
            f.setdefault("confirmed", False)
        return {"extracted_facts": facts, "eligibility_result": None, "pending_step": "eligibility",
                "turn": CONSUMED, "next": "eligibility"}

    if not facts:
        ui.say("Reading your documents now.")
        segments = [a for a in state.assignments if a.get("doc_id")]
        status_id = f"documents-{uuid.uuid4().hex[:12]}"
        ui.status(status_id, "Reading documents", "busy")
        records = {fid: await asyncio.to_thread(files.get, fid, state.session_id)
                   for fid in {a["file_id"] for a in segments}}

        async def one(a: dict[str, Any]) -> dict[str, dict[str, Any]]:
            doc = spec.document(a["doc_id"])
            rec = records.get(a["file_id"])
            return await extraction.extract(rec, a["pages"], doc) if doc and rec else {}

        results = await asyncio.gather(*(one(a) for a in segments), return_exceptions=True)
        failed = []
        statements: list[dict[str, Any]] = []
        for a, r in zip(segments, results):
            if isinstance(r, Exception):
                log.warning("Extraction failed for %s: %s", a["file_name"], r)
                failed.append(a["file_name"])
                continue
            if (parsed := extraction.pop_statement(r)) is not None:
                statements.append({"file_id": a["file_id"], "file_name": a["file_name"], "doc_id": a["doc_id"],
                                   **parsed})
            for key, fact in r.items():
                if face_match.is_photo_key(key):
                    continue  # computed by the face match before eligibility
                old = facts.get(key)
                if old is None or old.get("value") is None or (
                        fact.get("value") is not None and (fact.get("confidence") or 0) > (old.get("confidence") or 0)):
                    facts[key] = fact
        read = len(segments) - len(failed)
        if not failed:
            ui.status(status_id, "Documents read", "done")
        elif read:
            ui.status(status_id, f"Read {read} of {len(segments)} documents", "done")
        else:
            ui.status(status_id, "Couldn't read the documents", "error")
        external = await asyncio.to_thread(external_data.lookup, facts, [e.key for e in spec.external_fields])
        if failed:
            ui.say(f"I couldn't read {', '.join(failed)}. You can type the missing values below, or upload a clearer copy.")
        state_update = {"extracted_facts": facts, "external_data": external, "statements": statements}
    else:
        state_update = {}

    ui.say("Here's what I read from your documents. Please check the highlighted values, correct anything "
           "that's wrong, then confirm.")
    ui.block(verification_table(spec, facts))
    return {**state_update, "pending_step": "extract", "turn": CONSUMED, "next": None}


# ---------- eligibility ----------
def meters(spec: ProductSpec, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    units = {m.key: (m.unit or "").lower() for m in spec.metrics}
    out = []
    for r in results:
        if r["kind"] != "rule" or not (expr.is_number(r["value"]) and expr.is_number(r["limit"])):
            continue
        cond = next((x.condition for x in spec.rules if x.rule_id == r["rule_id"]), "")
        left = cond.split()[0] if cond else ""
        unit = units.get(left, "")
        if not (left.endswith("_pct") or "ratio" in left or "percent" in unit or "times" in unit):
            continue
        out.append({"type": "meter", "label": r["text"], "value": r["value"], "limit": r["limit"],
                    "operator": r["operator"], "value_display": r["value_display"],
                    "limit_display": r["limit_display"], "status": r["status"],
                    "why": ui.why([r["citation"]], [r["rule_id"]])})
    return out


def policy_source(citation: dict[str, Any] | None) -> str:
    """A rule's citation as "policy file, page N" ("" when it has none)."""
    c = citation or {}
    parts = [c.get("source"), f"page {c['page']}" if c.get("page") else None]
    return ", ".join(str(p) for p in parts if p)


def blocking_details(spec: ProductSpec, result: dict[str, Any], collected: dict[str, Any]) -> list[ApplicationDetail]:
    conds = {**{r.rule_id: r.condition for r in spec.rules}, **{c.check_id: c.condition for c in spec.cross_checks}}
    formulas = {m.key: m.formula for m in spec.metrics}
    keys: list[str] = []
    for rid in result["blocking"]:
        todo, seen = list(expr.names(conds[rid])), set()
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            if k in formulas:
                todo += list(expr.names(formulas[k]))
            elif k in collected and k not in spec.implied and k not in keys:
                keys.append(k)
    return [d for d in spec.details if d.key in keys]


@node
async def eligibility_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    result = state.eligibility_result  # reset to None whenever details, documents or values change
    face = state.face_match  # reset to None when documents change
    if not result:
        if face is None and face_match.photo_check_ids(spec):
            face = await compare_faces(spec, state)
        result = eligibility.evaluate(spec, state.collected_details, state.extracted_facts, state.external_data,
                                      face)
        result["explanation"] = await eligibility.explain(result)
    rows = [[r["text"], r["value_display"], f"{r['operator'] or ''} {r['limit_display']}".strip(), r["status"]]
            for r in result["results"]]
    # Under each check's name: the bank policy file (and page) its rule was read from.
    sources = [policy_source(r.get("citation")) for r in result["results"]]
    ui.say(result["explanation"])
    for m in meters(spec, result["results"]):
        ui.block(m)
    ui.block({"type": "table", "columns": ["Check", "Your value", "Policy limit", "Result"], "rows": rows,
              "row_notes": sources, "status_column": 3,
              "why": ui.why([r["citation"] for r in result["results"]], [r["rule_id"] for r in result["results"]])})
    if not result["can_submit"]:
        details = blocking_details(spec, result, state.collected_details)
        ui.say("This application can't be submitted as it stands. You can change your answers and check again.",
               why=ui.why([r["citation"] for r in result["results"] if r["rule_id"] in result["blocking"]],
                          result["blocking"]))
        ui.block(ui.buttons([(f"Change: {d.question}", {"type": "edit_detail", "key": d.key}) for d in details]
                            + [("Edit all details", {"type": "edit", "step": "details"})]))
        return {"eligibility_result": result, "face_match": face, "pending_step": "eligibility", "turn": CONSUMED,
                "next": None}
    return {"eligibility_result": result, "face_match": face, "pending_step": "confirm", "turn": CONSUMED,
            "next": "confirm"}


async def compare_faces(spec: ProductSpec, state: AppState) -> dict[str, Any]:
    """Compare the face on the identity document with the face on the PAN card (no threshold)."""
    id_doc, pan_doc = face_match.identity_and_pan(spec)

    async def side(doc: Any) -> tuple[dict[str, Any] | None, list[tuple[dict[str, Any], list[int]]]]:
        if doc is None:
            return None, []
        items = []
        for a in state.assignments:
            if a.get("doc_id") == doc.doc_id and (rec := await asyncio.to_thread(files.get, a["file_id"],
                                                                                 state.session_id)):
                items.append((rec, a.get("pages") or []))
        return {"doc_id": doc.doc_id, "name": doc.name}, items

    status_id = f"faces-{uuid.uuid4().hex[:12]}"
    ui.status(status_id, "Comparing photos on the identity document and PAN card", "busy")
    try:
        face = await asyncio.to_thread(face_match.compare, await side(id_doc), await side(pan_doc))
    except Exception as e:  # noqa: BLE001 - an unreadable image must not stop the eligibility check
        log.warning("Face match failed: %s", e)
        face = {"status": face_match.NO_FACE, "confidence": None, "similarity": None, "method": face_match.METHOD,
                "note": "The photos could not be compared.", "identity": {}, "pan": {}}
    done = face["status"] == face_match.COMPARED
    ui.status(status_id, f"Photos compared: {round(face['confidence'] * 100)}% match confidence" if done
              else "Photos could not be compared", "done" if done else "error")
    return face


# ---------- confirm, edit, submit ----------
def applicant_name(state: AppState) -> str | None:
    return external_data.identity(state.extracted_facts).get("name") or next(
        (f["value"] for k, f in state.extracted_facts.items() if k.endswith("_name") and isinstance(f.get("value"), str)),
        None)


@node
async def confirm_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    result = state.eligibility_result or {}
    fields = [{"label": "Loan", "value": spec.product.name}, {"label": "Applicant category", "value": spec.category.name}]
    for d in spec.details:
        v = state.collected_details.get(d.key)
        if d.type == "amount" and v is not None:
            fields.append({"label": d.question.rstrip("?"), "value": inr(v)})
    fields += [{"label": "Documents", "value": f"{len({a['doc_id'] for a in state.assignments if a.get('doc_id')})} "
                                               f"of {len(state.required_documents)} required provided"},
               {"label": "Result", "value": result.get("outcome", "-")},
               {"label": "For underwriter review", "value": str(len(result.get("attention", [])))}]
    ui.say("Here's the application summary. Submit it to an underwriter, or edit the details first.")
    ui.block({"type": "result_card", "title": "Application summary", "outcome": result.get("outcome"),
              "fields": fields})
    ui.block(ui.buttons([("Submit", {"type": "submit"}), ("Edit details", {"type": "edit", "step": "choose"})]))
    return {"pending_step": "confirm", "turn": CONSUMED, "next": None}


def details_table(spec: ProductSpec, collected: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for d in askable(spec, collected):
        if d.key in spec.implied:
            continue
        w = detail_widget(d)
        rows.append({"key": d.key, "label": d.question, "value": collected.get(d.key),
                     "display": intake.display(d, collected.get(d.key)), "editable": True, "flagged": False,
                     "input_type": w.get("input_type") or "select", "options": d.allowed_values or None})
    return {"type": "editable_table", "id": "details", "columns": ["Question", "Answer"], "rows": rows,
            "submit": {"label": "Save details", "action": "save_details"}}


@node
async def edit_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    message, action = state.answer()
    action = action or {}
    step = action.get("step")
    if action.get("type") == "save_details":
        collected = dict(state.collected_details)
        errors = []
        for key, raw in (action.get("values") or {}).items():
            d = detail_by_key(spec, key)
            if not d or raw in (None, ""):
                continue
            ok, value, err = intake.validate(d, raw)
            if ok:
                collected[key] = value
            else:
                errors.append(f"{d.question} {err}")
        if errors:
            ui.say(errors[0])
            ui.block(details_table(spec, collected))
            return {"collected_details": collected, "pending_step": "edit_details", "turn": CONSUMED, "next": None}
        if open_details(spec, collected):
            return {"collected_details": collected, "eligibility_result": None, "turn": CONSUMED, "next": "details"}
        return {"collected_details": collected, "eligibility_result": None, "turn": CONSUMED, "next": "requirements"}
    if step == "details" or (state.pending_step == "edit_details" and not step):
        ui.say("Change any answer, then save.")
        ui.block(details_table(spec, state.collected_details))
        return {"pending_step": "edit_details", "turn": CONSUMED, "next": None}
    if step == "documents":
        # A fresh set of documents: the earlier files and their assignments are dropped from the application (so
        # new uploads replace them, and the progress counts only the new ones), with everything read from them.
        return {"uploaded_files": [], "assignments": [], "statements": [], "face_match": None, "extracted_facts": {},
                "external_data": {}, "eligibility_result": None, "turn": CONSUMED, "next": "requirements"}
    if step == "extract":
        return {"eligibility_result": None, "pending_step": "extract", "turn": CONSUMED, "next": "extract"}
    ui.say("What would you like to change?")
    ui.block(ui.buttons([("My details", {"type": "edit", "step": "details"}),
                         ("My documents", {"type": "edit", "step": "documents"}),
                         ("Values read from documents", {"type": "edit", "step": "extract"})]))
    return {"turn": CONSUMED, "next": None}


def snapshot(spec: ProductSpec, state: AppState) -> dict[str, Any]:
    fspecs = field_specs(spec)
    docs = {d.doc_id: d.name for d in spec.documents}
    facts = []
    for key, f in state.extracted_facts.items():
        if face_match.is_photo_key(key):
            continue  # reported by the face match in the eligibility result
        fs = fspecs.get(key)
        facts.append({"key": key, "description": fs[0].description if fs else key, "value": f.get("value"),
                      "display": display(key, f.get("value")) if f.get("value") is not None else "Not found",
                      "confidence": f.get("confidence"), "doc_id": f.get("doc_id"),
                      "document": docs.get(f.get("doc_id"), f.get("doc_id")), "page": f.get("source_page"),
                      "method": f.get("method"), "confirmed": bool(f.get("confirmed"))})
    identity_keys = ("_name", "date_of_birth", "pan_number", "address")
    applicant, seen = [], set()
    for f in facts:
        kind = next((k for k in identity_keys if k in f["key"] and "employ" not in f["key"]), None)
        if kind and kind not in seen and f["value"] is not None:
            seen.add(kind)
            applicant.append({"label": f["description"], "display": f["display"], "document": f["document"]})
    ext = [{"key": e.key, "description": e.description, "source": e.source,
            "display": display(e.key, state.external_data.get(e.key))} for e in spec.external_fields
           if e.key in state.external_data]
    return {
        "session_id": state.session_id, "product": spec.product.model_dump(), "category": state.category,
        "applicant_name": applicant_name(state), "applicant": applicant,
        "details": [{"key": d.key, "question": d.question, "value": state.collected_details.get(d.key),
                     "display": intake.display(d, state.collected_details.get(d.key))}
                    for d in spec.details if d.key in state.collected_details],
        "required_documents": [{k: v for k, v in d.items() if k != "citation"} | {"citation": d.get("citation")}
                               for d in state.required_documents],
        "files": state.uploaded_files,
        "assignments": [{**a, "doc_name": docs.get(a.get("doc_id"))} for a in state.assignments],
        "extracted_facts": facts, "statements": [{**s, "doc_name": docs.get(s["doc_id"], s["doc_id"])}
                                                 for s in state.statements],
        "external_data": state.external_data, "external_data_display": ext,
        "eligibility_result": state.eligibility_result, "corpus_hash": spec.corpus_hash,
    }


@node
async def submit_node(state: AppState) -> dict[str, Any]:
    spec = await spec_of(state)
    result = state.eligibility_result
    if state.application_number:
        ui.say(f"This application is already submitted as {state.application_number}.")
        ui.block({"type": "application_card", "number": state.application_number,
                  "report_url": f"/api/applications/{state.application_number}/report"})
        return {"turn": CONSUMED, "next": None}
    if not result or not result.get("can_submit"):
        ui.say("This application can't be submitted yet: it doesn't meet a policy rule that can't be waived.")
        return {"turn": CONSUMED, "next": "eligibility" if result else None}
    doc = await asyncio.to_thread(application.submit, snapshot(spec, state))
    ui.say(f"Done. The application is with an underwriter. The application number is {doc['number']}.")
    ui.block({"type": "application_card", "number": doc["number"],
              "report_url": f"/api/applications/{doc['number']}/report", "status": doc["status"]})
    return {"application_number": doc["number"], "pending_step": "done", "turn": CONSUMED, "next": None}


@node
async def other_node(state: AppState) -> dict[str, Any]:
    if state.pending_step == "done" and state.application_number:
        ui.say(f"The application {state.application_number} is with an underwriter. I can answer policy "
               "questions or start a new application.")
    else:
        ui.say("I can answer questions about our loan policies, or help you apply for a loan.")
    ui.block(ui.buttons([("Apply for a loan", {"type": "start_application"})]))
    return {"turn": CONSUMED, "next": None}


# ---------- graph ----------
# Where each node can hand over within a turn (the "next" values it returns); every node can also end the
# turn (END). Declared per node so the drawn graph shows only the real transitions, and an undeclared
# "next" fails loudly instead of being followed. Keep in sync with the nodes' returns.
FOLLOWS: dict[str, list[str]] = {
    "qna": sorted(set(router.STEP_NODE.values())),  # re-prompts the step in progress
    "product": ["category"],
    "category": ["details"],
    "details": ["requirements"],
    "requirements": ["eligibility"],
    "documents": ["extract"],
    "extract": ["eligibility"],
    "eligibility": ["confirm"],
    "confirm": [],
    "edit": ["details", "requirements", "extract"],
    "submit": ["eligibility"],
    "other": [],
}


def build():
    g = StateGraph(AppState)
    g.add_node("router", route_node)
    impl = {"qna": qna_node, "product": product_node, "category": category_node, "details": details_node,
            "requirements": requirements_node, "documents": documents_node, "extract": extract_node,
            "eligibility": eligibility_node, "confirm": confirm_node, "edit": edit_node, "submit": submit_node,
            "other": other_node}
    for name, fn in impl.items():
        g.add_node(name, fn)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", after_router, {n: n for n in impl})
    for name in impl:
        g.add_conditional_edges(name, follow, {**{n: n for n in FOLLOWS[name]}, END: END})
    return g.compile()


GRAPH = build()


async def run(state: AppState):
    """Yield the custom stream events of one turn, then ("state", final AppState)."""
    final: Any = None
    async for mode, chunk in GRAPH.astream(state, stream_mode=["custom", "values"], config={"recursion_limit": 40}):
        if mode == "custom":
            yield "event", chunk
        else:
            final = chunk
    if isinstance(final, dict):
        final = AppState.model_validate(final)
    yield "state", final or state

