"""Conversation and workflow state, owned by the orchestrator and saved in the `sessions` collection."""
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.db import SESSIONS, collection

Step = Literal["product", "category", "details", "confirm_details", "documents", "extract", "eligibility",
               "confirm", "edit_details", "done"]


class Turn(BaseModel):
    """The user's input for this invocation of the graph."""
    message: str | None = None
    action: dict[str, Any] | None = None
    consumed: bool = False  # set once a node has used it as an answer


class AppState(BaseModel):
    # --- 7.1 ---
    session_id: str
    product: dict[str, Any] | None = None  # Product (product_id, name, ...)
    category: str | None = None
    collected_details: dict[str, Any] = Field(default_factory=dict)
    required_documents: list[dict[str, Any]] = Field(default_factory=list)  # doc_id, name, reason, citation
    uploaded_files: list[dict[str, Any]] = Field(default_factory=list)  # file_id, name, pages, sha256, status
    assignments: list[dict[str, Any]] = Field(default_factory=list)  # file_id, segment, pages, doc_id, confidence
    extracted_facts: dict[str, dict[str, Any]] = Field(default_factory=dict)  # key -> value, confidence, source
    statements: list[dict[str, Any]] = Field(default_factory=list)  # parsed bank statement transactions, per file
    face_match: dict[str, Any] | None = None  # identity document vs PAN face comparison (services.face_match)
    eligibility_result: dict[str, Any] | None = None
    pending_step: Step | None = None
    application_number: str | None = None
    # --- supporting ---
    pending_detail: str | None = None  # the detail key being asked
    proposed_details: dict[str, Any] = Field(default_factory=dict)  # several answers parsed, awaiting confirmation
    external_data: dict[str, Any] = Field(default_factory=dict)
    request_text: str = ""  # what the customer said when asking to apply (used to infer product / category)
    history: list[dict[str, str]] = Field(default_factory=list)  # {role, text} for the router and QnA
    # --- per turn ---
    turn: Turn = Field(default_factory=Turn)
    route: str | None = None
    next: str | None = None

    @property
    def in_progress(self) -> bool:
        return self.pending_step is not None and self.pending_step != "done"

    def answer(self) -> tuple[str | None, dict[str, Any] | None]:
        """The unconsumed user input (message, action), if any."""
        if self.turn.consumed:
            return None, None
        return self.turn.message, self.turn.action


def new_application(state: AppState) -> dict[str, Any]:
    """Fields reset when a new application starts in the same chat."""
    return {"product": None, "category": None, "collected_details": {}, "required_documents": [],
            "uploaded_files": [], "assignments": [], "extracted_facts": {}, "statements": [], "face_match": None,
            "eligibility_result": None,
            "pending_step": None, "application_number": None, "pending_detail": None, "proposed_details": {},
            "external_data": {}, "request_text": ""}


# ---------- persistence ----------
def load(session_id: str) -> tuple[AppState, list[dict[str, Any]]]:
    doc = collection(SESSIONS).find_one({"_id": session_id})
    if not doc:
        return AppState(session_id=session_id), []
    return AppState.model_validate({**doc.get("state", {}), "session_id": session_id}), doc.get("messages", [])


TITLE_LENGTH = 80


def list_for(owner: str, limit: int = 100) -> list[dict[str, Any]]:
    """The owner's conversations that have at least one message, most recently active first."""
    docs = collection(SESSIONS).aggregate([
        {"$match": {"owner": owner, "messages.0": {"$exists": True}}},
        {"$sort": {"updated_at": -1}},
        {"$limit": limit},
        {"$project": {
            "created_at": 1, "updated_at": 1, "message_count": {"$size": "$messages"},
            "first_user": {"$arrayElemAt": [{"$filter": {"input": "$messages", "as": "m",
                                                         "cond": {"$eq": ["$$m.role", "user"]}}}, 0]},
            "product": "$state.product.name", "application_number": "$state.application_number",
            "pending_step": "$state.pending_step",
        }},
    ])
    out = []
    for d in docs:
        title = ((d.get("first_user") or {}).get("text") or "").strip() or "Conversation"
        out.append({"session_id": d["_id"], "title": title[:TITLE_LENGTH],
                    "created_at": d.get("created_at"), "updated_at": d.get("updated_at"),
                    "message_count": d.get("message_count", 0), "product": d.get("product"),
                    "application_number": d.get("application_number"), "pending_step": d.get("pending_step")})
    return out


def transcript(session_id: str) -> tuple[str | None, list[dict[str, Any]]]:
    """(owner, saved messages) of a conversation; (None, []) when it does not exist."""
    doc = collection(SESSIONS).find_one({"_id": session_id}, {"owner": 1, "messages": 1})
    if not doc:
        return None, []
    return doc.get("owner"), doc.get("messages", [])


def delete(session_id: str) -> bool:
    """Delete a conversation (its messages and workflow state). True when it existed."""
    return collection(SESSIONS).delete_one({"_id": session_id}).deleted_count == 1


def save(state: AppState, new_messages: list[dict[str, Any]]) -> None:
    now = datetime.now(timezone.utc)
    data = state.model_dump(exclude={"turn", "route", "next"})
    collection(SESSIONS).update_one(
        {"_id": state.session_id},
        {"$set": {"state": data, "updated_at": now}, "$setOnInsert": {"created_at": now},
         "$push": {"messages": {"$each": new_messages}}},
        upsert=True,
    )
