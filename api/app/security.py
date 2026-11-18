"""Passwords, login tokens and access control.

Tokens are signed JWTs (HS256) that expire AUTH_TOKEN_TTL_MINUTES after login.
Every protected request re-reads the user from the database, so a deactivated
account or a changed role takes effect immediately, even with a valid token.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.config import settings
from app.db import get_db

# ---------- passwords ----------
_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITERATIONS)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split("$", 1)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITERATIONS)
    return hmac.compare_digest(digest.hex(), expected)


# ---------- tokens ----------
_ALGORITHM = "HS256"


class CurrentUser(BaseModel):
    username: str
    name: str
    role: str


def create_access_token(username: str) -> tuple[str, datetime]:
    """Signed token for `username`. Returns (token, expiry time in UTC)."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.auth_token_ttl_minutes)
    payload = {"sub": username, "iat": now, "exp": expires, "iss": settings.auth_issuer}
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALGORITHM), expires


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


# ---------- dependencies ----------
_bearer = HTTPBearer(auto_error=False)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> CurrentUser:
    """The signed-in user, from the `Authorization: Bearer <token>` header."""
    if creds is None:
        raise _unauthorized("Please sign in.")
    try:
        payload = jwt.decode(
            creds.credentials,
            settings.jwt_secret,
            algorithms=[_ALGORITHM],  # fixed list: blocks "alg: none" and algorithm swaps
            issuer=settings.auth_issuer,
            options={"require": ["sub", "iat", "exp", "iss"]},
        )
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Your session has expired. Please sign in again.") from None
    except jwt.InvalidTokenError:
        raise _unauthorized("Invalid session. Please sign in again.") from None

    user = get_db()["users"].find_one({"username": payload["sub"]}, {"name": 1, "role": 1, "active": 1})
    if not user or not user.get("active", True):
        raise _unauthorized("This account is no longer active.")
    return CurrentUser(username=payload["sub"], name=user.get("name", payload["sub"]), role=user["role"])


def require_roles(*roles: str) -> Callable[..., CurrentUser]:
    """Dependency that allows only users with one of `roles`."""

    def check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have access to this action.")
        return user

    return check
