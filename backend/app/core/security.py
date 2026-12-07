"""Password hashing, JWT, RBAC dependencies, rate limiting and PII redaction."""
from __future__ import annotations

import re
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

ROLE_ORG_ADMIN = "org_admin"
ROLE_ORG_MEMBER = "org_member"
ROLE_CONSULTANT = "consultant"
ROLE_PLATFORM_ADMIN = "platform_admin"
CLIENT_ROLES = {ROLE_ORG_ADMIN, ROLE_ORG_MEMBER}
INTERNAL_ROLES = {ROLE_CONSULTANT, ROLE_PLATFORM_ADMIN}

_bearer = HTTPBearer(auto_error=False)


# ---------- passwords ----------
def validate_password_strength(pw: str) -> None:
    if len(pw) < 12:
        raise ValueError("Password must be at least 12 characters")
    if not (re.search(r"[a-z]", pw) and re.search(r"[A-Z]", pw) and re.search(r"\d", pw)):
        raise ValueError("Password must include upper-case, lower-case and a digit")


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt(rounds=12)).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


# ---------- tokens ----------
def create_access_token(user_id: str, org_id: str | None, role: str) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {"sub": user_id, "org": org_id, "role": role, "iat": now,
               "exp": now + timedelta(minutes=s.access_token_minutes), "jti": uuid.uuid4().hex}
    return jwt.encode(payload, s.secret_key, algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, get_settings().secret_key, algorithms=["HS256"], options={"require": ["exp", "sub"]})


# ---------- current user / RBAC ----------
def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)
):
    from app.models.tenancy import User  # local import avoids cycles

    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated",
                                 headers={"WWW-Authenticate": "Bearer"})
    if creds is None:
        raise unauthorized
    try:
        claims = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise unauthorized
    user = db.get(User, claims["sub"])
    # Authorisation always comes from the database, never from token claims alone.
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_roles(*roles: str):
    def dep(user=Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return user
    return dep


def require_client(user=Depends(get_current_user)):
    if user.role not in CLIENT_ROLES or not user.org_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Client account required")
    return user


# ---------- login throttling (in-memory; use Redis behind multiple workers) ----------
_failures: dict[str, list[float]] = defaultdict(list)


def _key(request: Request, email: str) -> str:
    return f"{request.client.host if request.client else '-'}|{email.lower()}"


def check_login_allowed(request: Request, email: str) -> None:
    s = get_settings()
    k = _key(request, email)
    now = time.time()
    _failures[k] = [t for t in _failures[k] if now - t < s.login_lockout_seconds]
    if len(_failures[k]) >= s.login_max_failures:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts. Try again later.")


def record_login_failure(request: Request, email: str) -> None:
    _failures[_key(request, email)].append(time.time())


def clear_login_failures(request: Request, email: str) -> None:
    _failures.pop(_key(request, email), None)


def reset_throttle() -> None:
    _failures.clear()


# ---------- PII redaction (data minimisation) ----------
_PII = [
    ("AADHAAR", re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)")),
]


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Replace likely personal identifiers in free text. Returns (clean_text, kinds_found)."""
    found: list[str] = []
    for kind, rx in _PII:
        if rx.search(text):
            found.append(kind)
            text = rx.sub(f"[REDACTED-{kind}]", text)
    return text, found
