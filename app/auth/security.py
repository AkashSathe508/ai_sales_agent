"""Password hashing, JWT access tokens, and refresh token utilities."""

from __future__ import annotations

import hashlib
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.config.settings import get_settings

# Precomputed dummy hash for constant-time verification when user does not exist
_DUMMY_HASH = bcrypt.hashpw(b"dummy-constant-time-check", bcrypt.gensalt()).decode("utf-8")


def _secret_key() -> str:
    return os.getenv("SECRET_KEY", "").strip() or get_settings().app.secret_key


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    target = (password_hash or _DUMMY_HASH).encode("utf-8")
    try:
        matched = bcrypt.checkpw(plain_password.encode("utf-8"), target)
    except ValueError:
        return False
    return bool(password_hash) and matched


def create_access_token(
    *,
    user_id: str,
    organization_id: str,
    role: str,
    email: str,
    expires_minutes: int | None = None,
) -> tuple[str, int]:
    settings = get_settings()
    ttl_minutes = expires_minutes or settings.app.access_token_expire_minutes
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=ttl_minutes)
    payload: dict[str, Any] = {
        "sub": user_id,
        "org_id": organization_id,
        "role": role,
        "email": email,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, _secret_key(), algorithm="HS256")
    return token, ttl_minutes * 60


def decode_access_token(token: str) -> dict[str, Any]:
    payload = jwt.decode(token, _secret_key(), algorithms=["HS256"])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def generate_refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(48)
    return raw, hash_refresh_token(raw)


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt
