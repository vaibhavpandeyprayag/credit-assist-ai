"""Sign-in and access control.

    POST /api/auth/login   {username, password, role: "rm" | "uw" | "admin"} -> {access_token, expires_at, user}
    GET  /api/auth/me      the signed-in user

Every other endpoint takes `Authorization: Bearer <token>` through the dependencies below.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.db import SESSIONS, collection
from app.services import users

router = APIRouter(prefix="/api/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


async def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict[str, Any]:
    if creds is None:
        raise _unauthorized("Please sign in.")
    try:
        return await asyncio.to_thread(users.user_from_token, creds.credentials)
    except users.AuthError as e:
        raise _unauthorized(str(e)) from None


def require_role(*roles: str):
    async def check(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        if user["role"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not have access to this.")
        return user
    return check


def own_session(session_id: str, user: dict[str, Any]) -> None:
    """A chat session belongs to the user who first used it; anyone else gets a 403."""
    col = collection(SESSIONS)
    col.update_one({"_id": session_id}, {"$setOnInsert": {"owner": user["username"],
                                                          "created_at": datetime.now(timezone.utc)}}, upsert=True)
    col.update_one({"_id": session_id, "owner": {"$exists": False}}, {"$set": {"owner": user["username"]}})
    doc = col.find_one({"_id": session_id}, {"owner": 1}) or {}
    if doc.get("owner") != user["username"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This conversation belongs to another user.")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    role: users.Role


@router.post("/login")
async def login(body: LoginRequest) -> dict[str, Any]:
    user = await asyncio.to_thread(users.authenticate, body.username.strip(), body.password)
    if not user:
        raise _unauthorized("The username or password is incorrect.")
    if user["role"] != body.role:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            f"This is not a {users.ROLE_LABEL[body.role]} account. Use the "
                            f"{users.ROLE_LABEL.get(user['role'], user['role'])} sign-in instead.")
    token, expires = users.create_token(user)
    return {"access_token": token, "token_type": "bearer", "expires_at": expires, "user": users.public(user)}


@router.get("/me")
async def me(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
    return users.public(user)
