from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.db import get_db
from app.security import (
    CurrentUser,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

Portal = Literal["rm", "staff"]

# Roles allowed to sign in through each login page.
PORTAL_ROLES: dict[str, set[str]] = {
    "rm": {"RM"},
    "staff": {"Underwriter", "Admin"},
}

# Hash used to keep response time similar when the user does not exist.
_DUMMY_HASH = hash_password("not-a-real-password")


class LoginRequest(BaseModel):
    username: str
    password: str
    portal: Portal


class LoginResponse(BaseModel):
    username: str
    name: str
    role: str
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest) -> LoginResponse:
    user = get_db()["users"].find_one({"username": body.username.strip().lower()})

    stored = user["password_hash"] if user else _DUMMY_HASH
    password_ok = verify_password(body.password, stored)
    if not user or not password_ok or not user.get("active", True):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username or password.")

    if user["role"] not in PORTAL_ROLES[body.portal]:
        where = "the RM login" if user["role"] == "RM" else "the Underwriter / Admin login"
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Your account must sign in through {where}.")

    token, expires = create_access_token(user["username"])
    return LoginResponse(
        username=user["username"],
        name=user.get("name", user["username"]),
        role=user["role"],
        access_token=token,
        expires_at=expires,
    )


@router.get("/me", response_model=CurrentUser)
def me(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """The signed-in user. Handy for checking that a token is still valid."""
    return user
