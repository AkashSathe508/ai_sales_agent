"""FastAPI dependencies for authenticated user and role-based access control."""

from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, Query, status
from sqlalchemy import select

from app.auth.security import decode_access_token
from app.database.api_store import get_session_factory
from app.database.models.orm_models import Organization, User


@dataclass(frozen=True)
class AuthUser:
    user_id: str
    organization_id: str
    organization_name: str
    email: str
    full_name: str
    role: str


def get_current_user(
    authorization: str | None = Header(default=None),
    access_token: str | None = Query(default=None),
) -> AuthUser:
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif access_token:
        token = access_token.strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_id = payload.get("sub")
    org_id = payload.get("org_id")
    if not user_id or not org_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token claims")

    factory = get_session_factory()
    with factory() as session:
        user = session.scalar(
            select(User).where(User.id == user_id, User.organization_id == org_id)
        )
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is inactive or does not exist",
            )
        org = session.scalar(select(Organization).where(Organization.id == org_id))
        return AuthUser(
            user_id=user.id,
            organization_id=user.organization_id,
            organization_name=org.name if org else org_id,
            email=user.email,
            full_name=user.name,
            role=user.role,
        )


def require_role(*allowed_roles: str):
    allowed = {r.lower() for r in allowed_roles}

    def _checker(current_user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if current_user.role.lower() not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(sorted(allowed))}",
            )
        return current_user

    return _checker
