"""Staff accounts and sign-in tokens (plain service, not an agent).

Three roles: "rm" (Relationship Manager: chats with applicants and submits applications), "uw"
(Underwriter: reviews submitted applications) and "admin" (Admin: the observability dashboard).
Passwords are stored as salted PBKDF2-SHA256 hashes.
Tokens are HS256 JWTs signed with JWT_SECRET.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import jwt

from app.config import settings
from app.db import USERS, collection

log = logging.getLogger(__name__)

Role = Literal["rm", "uw", "admin"]
ROLE_LABEL: dict[str, str] = {"rm": "Relationship Manager", "uw": "Underwriter", "admin": "Admin"}
ITERATIONS = 200_000
ALGORITHM = "HS256"
ISSUER = "credit-assist-api"

# Demo accounts, created on startup when missing (existing accounts are never changed).
DEMO_USERS = [
    {"username": "rm1", "password": "123", "name": "Aarav Shah", "role": "rm"},
    {"username": "uw1", "password": "123", "name": "Meera Iyer", "role": "uw"},
    {"username": "admin", "password": "123", "name": "Admin", "role": "admin"},
]

_secret = settings.jwt_secret or secrets.token_urlsafe(48)
if not settings.jwt_secret:
    log.warning("JWT_SECRET is not set: using a random secret, so every sign-in ends when the API restarts.")


class AuthError(Exception):
    """The token is missing, invalid or expired."""


# ---------- passwords ----------
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, expected = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), expected)


# ---------- accounts ----------
def public(user: dict[str, Any]) -> dict[str, Any]:
    return {"username": user["username"], "name": user["name"], "role": user["role"],
            "role_label": ROLE_LABEL.get(user["role"], user["role"])}


def ensure_demo_users() -> None:
    col = collection(USERS)
    col.create_index("username", unique=True)
    now = datetime.now(timezone.utc)
    for u in DEMO_USERS:
        col.update_one(
            {"_id": u["username"]},
            {"$setOnInsert": {"username": u["username"], "name": u["name"], "role": u["role"], "active": True,
                              "password_hash": hash_password(u["password"]), "created_at": now}},
            upsert=True,
        )


def get(username: str) -> dict[str, Any] | None:
    user = collection(USERS).find_one({"_id": username})
    return user if user and user.get("active", True) else None


# A real hash of a random password: unknown usernames cost the same time as wrong passwords.
_DUMMY_HASH = hash_password(secrets.token_hex(8))


def authenticate(username: str, password: str) -> dict[str, Any] | None:
    user = get(username)
    if not user:
        verify_password(password, _DUMMY_HASH)
        return None
    return user if verify_password(password, user.get("password_hash", "")) else None


# ---------- tokens ----------
def create_token(user: dict[str, Any]) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.auth_token_ttl_minutes)
    payload = {"sub": user["username"], "role": user["role"], "iat": now, "exp": expires, "iss": ISSUER}
    return jwt.encode(payload, _secret, algorithm=ALGORITHM), expires


def user_from_token(token: str) -> dict[str, Any]:
    """The active account the token was issued to (re-read, so a deactivated account stops at once)."""
    try:
        payload = jwt.decode(token, _secret, algorithms=[ALGORITHM], issuer=ISSUER,
                             options={"require": ["sub", "exp", "iat", "iss"]})
    except jwt.ExpiredSignatureError:
        raise AuthError("Your session has expired. Please sign in again.") from None
    except jwt.InvalidTokenError:
        raise AuthError("Please sign in again.") from None
    user = get(payload["sub"])
    if not user:
        raise AuthError("This account is no longer active.")
    return user
