"""Saved chats: create once, overwrite on every later save, rename, delete.

The owner is always the signed-in user from the token, never a client-supplied
name, so users can only see and change their own chats.
"""
import re
from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints
from pymongo import DESCENDING, ReturnDocument
from pymongo.collection import Collection

from rag import Citation

from app.config import settings
from app.db import get_db
from app.security import CurrentUser, get_current_user

router = APIRouter(prefix="/api/chats", tags=["chats"])

TITLE_MAX_CHARS = 60  # automatic title, from the first question
RENAME_MAX_CHARS = 100  # title typed by the user
LIST_LIMIT = 50
NOT_FOUND = "Chat not found. It may have been deleted."

_indexed = False


def _chats() -> Collection:
    global _indexed
    col = get_db()[settings.chats_collection]
    if not _indexed:
        col.create_index([("username", 1), ("updated_at", DESCENDING)])
        _indexed = True
    return col


# ---------- models ----------
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=20000)
    found: bool | None = None  # assistant only: False = "not found in policy"
    citations: list[Citation] = Field(default_factory=list)


class SaveChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=500)


class RenameChatRequest(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=RENAME_MAX_CHARS)]


class ChatSummary(BaseModel):
    id: str
    title: str
    updated_at: datetime


class ChatDetail(ChatSummary):
    messages: list[ChatMessage]


# ---------- helpers ----------
def _title(messages: list[ChatMessage]) -> str:
    first = next((m.text for m in messages if m.role == "user"), "Untitled chat")
    text = re.sub(r"\s+", " ", first).strip()
    return text if len(text) <= TITLE_MAX_CHARS else text[: TITLE_MAX_CHARS - 1].rstrip() + "\u2026"


def _oid(chat_id: str) -> ObjectId:
    if not ObjectId.is_valid(chat_id):
        raise HTTPException(404, "Chat not found.")
    return ObjectId(chat_id)


def _owned(chat_id: str, user: CurrentUser) -> dict[str, Any]:
    """Filter matching this chat only if the signed-in user owns it. Someone
    else's chat gives the same 404 as a missing one, so ids cannot be probed."""
    return {"_id": _oid(chat_id), "username": user.username}


def _summary(doc: dict[str, Any]) -> ChatSummary:
    return ChatSummary(id=str(doc["_id"]), title=doc["title"], updated_at=doc["updated_at"])


# ---------- routes ----------
@router.get("", response_model=list[ChatSummary])
def list_chats(user: CurrentUser = Depends(get_current_user)) -> list[ChatSummary]:
    docs = (
        _chats()
        .find({"username": user.username}, {"title": 1, "updated_at": 1})
        .sort("updated_at", DESCENDING)
        .limit(LIST_LIMIT)
    )
    return [_summary(d) for d in docs]


@router.get("/{chat_id}", response_model=ChatDetail)
def get_chat(chat_id: str, user: CurrentUser = Depends(get_current_user)) -> ChatDetail:
    doc = _chats().find_one(_owned(chat_id, user))
    if not doc:
        raise HTTPException(404, NOT_FOUND)
    return ChatDetail(**_summary(doc).model_dump(), messages=doc["messages"])


@router.post("", response_model=ChatSummary, status_code=201)
def create_chat(body: SaveChatRequest, user: CurrentUser = Depends(get_current_user)) -> ChatSummary:
    now = datetime.now(timezone.utc)
    doc = {
        "username": user.username,
        "title": _title(body.messages),
        "messages": [m.model_dump() for m in body.messages],
        "created_at": now,
        "updated_at": now,
    }
    doc["_id"] = _chats().insert_one(doc).inserted_id
    return _summary(doc)


@router.put("/{chat_id}", response_model=ChatSummary)
def update_chat(
    chat_id: str, body: SaveChatRequest, user: CurrentUser = Depends(get_current_user)
) -> ChatSummary:
    """Overwrite the whole conversation of an existing chat. The title is kept,
    so a renamed chat stays renamed."""
    doc = _chats().find_one_and_update(
        _owned(chat_id, user),
        {"$set": {"messages": [m.model_dump() for m in body.messages], "updated_at": datetime.now(timezone.utc)}},
        projection={"title": 1, "updated_at": 1},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        raise HTTPException(404, NOT_FOUND)
    return _summary(doc)


@router.patch("/{chat_id}", response_model=ChatSummary)
def rename_chat(
    chat_id: str, body: RenameChatRequest, user: CurrentUser = Depends(get_current_user)
) -> ChatSummary:
    """Change only the title. The list order (last updated) does not change."""
    doc = _chats().find_one_and_update(
        _owned(chat_id, user),
        {"$set": {"title": re.sub(r"\s+", " ", body.title)}},
        projection={"title": 1, "updated_at": 1},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        raise HTTPException(404, NOT_FOUND)
    return _summary(doc)


@router.delete("/{chat_id}", status_code=204, response_class=Response)
def delete_chat(chat_id: str, user: CurrentUser = Depends(get_current_user)) -> Response:
    if _chats().delete_one(_owned(chat_id, user)).deleted_count == 0:
        raise HTTPException(404, NOT_FOUND)
    return Response(status_code=204)
