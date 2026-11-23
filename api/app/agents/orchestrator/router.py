"""Router: runs on every user message and decides which node handles it.

Widget clicks arrive as actions and go straight to their step. Typed messages are classified as
qna (a question about policy or loans), apply (wants to start an application), answer (replies to
what the assistant asked), or other. At a step that offers buttons, a typed message can also stand
for one of them ("continue", "submit it", "change the tenure to 20 years"): `typed_action` picks it.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app import llm
from app.agents.orchestrator.state import AppState

Kind = Literal["qna", "apply", "answer", "other"]

# Step that consumes the next answer, per pending_step.
STEP_NODE = {"product": "product", "category": "category", "details": "details", "confirm_details": "details",
             "documents": "documents", "extract": "extract", "eligibility": "eligibility", "confirm": "confirm",
             "edit_details": "edit"}

ACTION_NODE = {"start_application": "product", "select_product": "product", "select_category": "category",
               "answer_detail": "details", "confirm_details": "details", "change_details": "details",
               "edit_detail": "details", "files_uploaded": "documents", "assign": "documents",
               "continue_documents": "documents", "confirm_fields": "extract", "submit": "submit", "edit": "edit",
               "save_details": "edit", "ask": "qna"}


class Classified(BaseModel):
    kind: Kind


INSTRUCTIONS = (
    "TASK: classify the customer's latest message.\n"
    "- qna: a question about loans, eligibility, rates, fees, documents or bank policy (even mid-application).\n"
    "- apply: the customer wants to apply for or start a loan application.\n"
    "- answer: a reply to what the assistant just asked (a value, a choice, 'yes', 'done', 'continue', "
    "a correction).\n"
    "- other: greetings, thanks, or anything else.\n"
    "Context: {context}\nLast assistant message: {last}\nCustomer message: {message}"
)


async def classify(state: AppState, message: str) -> Kind:
    last = next((h["text"] for h in reversed(state.history) if h["role"] == "assistant"), "")[:500]
    context = (f"an application is in progress at step '{state.pending_step}'" if state.in_progress
               else "no application in progress")
    try:
        r = await llm.structured(Classified, llm.messages(
            "CONVERSATION CONTEXT", INSTRUCTIONS.format(context=context, last=last or "-", message=message)), "low")
        return r.kind
    except llm.LLMError:
        return "answer" if state.in_progress else "qna"


# ---------- typed commands ----------
# What each step's buttons do, so a typed message ("submit it", "looks right", "change the loan amount to
# 10 lakh") can do the same. The graph builds the context (details, files, values) and checks the result.
ACTION_HELP = {
    "confirm_details": "the answers just listed are right: save them",
    "change_details": "the answers just listed are not right: ask the questions one at a time",
    "continue_documents": "go on and read the uploaded documents",
    "assign": "file an uploaded file part (file_id, segment) under a document type (doc_id)",
    "confirm_fields": "the values read from the documents are right; put any corrections the user gives in values",
    "answer_detail": "set one application detail (key) to the new value the user gives (value)",
    "edit_detail": "change one application detail (key), but the user has not said the new value",
    "edit": "go back and change something; step: details, documents, extract (values read from documents) "
            "or choose (not said what)",
    "submit": "submit the application to an underwriter now",
    "save_details": "save new values for several application details (values)",
}
EDIT_STEPS = ["details", "documents", "extract", "choose"]

TYPED_INSTRUCTIONS = (
    "TASK: the user typed the message below at step '{step}' instead of clicking a button. Pick the one action "
    "it asks for from this list:\n{actions}\n- none: the message asks for none of these, is a question, is "
    "unclear, or is only partly one of them.\n"
    "Rules: choose 'submit' only when the user clearly tells you to submit now (a question about submitting is "
    "'none'). Copy keys, file ids and document ids exactly from the lists above. For a value, copy what the user "
    "wrote (for example '10 lakh' or '20-06-2000'). Leave every field that the action does not use null or empty.\n"
    "User message: {message}"
)


def typed_schema(allowed: list[str]) -> dict:
    s, n = {"type": "string"}, {"type": "null"}
    pair = {"type": "object", "additionalProperties": False, "required": ["key", "value"],
            "properties": {"key": s, "value": s}}
    return {
        "type": "object", "additionalProperties": False,
        "required": ["action", "key", "value", "step", "file_id", "segment", "doc_id", "values"],
        "properties": {
            "action": {"type": "string", "enum": [*allowed, "none"]},
            "key": {"anyOf": [s, n]}, "value": {"anyOf": [s, n]},
            "step": {"anyOf": [{"type": "string", "enum": EDIT_STEPS}, n]},
            "file_id": {"anyOf": [s, n]}, "segment": {"anyOf": [{"type": "integer"}, n]},
            "doc_id": {"anyOf": [s, n]},
            "values": {"type": "array", "items": pair},
        },
    }


async def typed_action(step: str, message: str, context: str, allowed: list[str]) -> dict | None:
    """The button action a typed message asks for (unchecked), or None."""
    actions = "\n".join(f"- {a}: {ACTION_HELP[a]}" for a in allowed)
    try:
        data = await llm.structured(typed_schema(allowed), llm.messages(
            context, TYPED_INSTRUCTIONS.format(step=step, actions=actions, message=message)), "low",
            name="typed_action")
    except llm.LLMError:
        return None
    return None if data.get("action") in (None, "none") else data


async def route(state: AppState) -> str:
    action = state.turn.action
    if action:
        return ACTION_NODE.get(str(action.get("type")), "other")
    message = (state.turn.message or "").strip()
    if not message:
        return STEP_NODE.get(state.pending_step or "", "other")
    kind = await classify(state, message)
    if kind == "qna":
        return "qna"
    if state.in_progress:
        return STEP_NODE.get(state.pending_step or "", "other")
    return "product" if kind == "apply" else "other"
