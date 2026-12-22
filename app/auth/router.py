"""Authentication & user management API router."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select

from app.auth.deps import AuthUser, get_current_user, require_role
from app.auth.rate_limit import login_rate_limiter
from app.auth.schemas import (
    ChangePasswordRequest,
    InviteUserRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserProfileUpdate,
    UserResponse,
)
from app.auth.security import (
    create_access_token,
    ensure_utc,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.config.settings import get_settings
from app.database.api_store import get_session_factory
from app.database.models.orm_models import Organization, RefreshToken, User
from app.database.repositories.sql_crm_repository import seed_demo_crm_for_org

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "refresh_token"
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def _user_response(user: User, org_name: str) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.name,
        role=user.role,
        organization_id=user.organization_id,
        organization_name=org_name,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _issue_session_tokens(
    *,
    session,
    response: Response,
    user: User,
    org_name: str,
) -> TokenResponse:
    settings = get_settings()
    access_token, expires_in = create_access_token(
        user_id=user.id,
        organization_id=user.organization_id,
        role=user.role,
        email=user.email,
    )
    raw_refresh, refresh_hash = generate_refresh_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.app.refresh_token_expire_days)
    session.add(
        RefreshToken(
            id=f"rt_{uuid.uuid4().hex}",
            token_hash=refresh_hash,
            user_id=user.id,
            organization_id=user.organization_id,
            expires_at=expires_at,
        )
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        max_age=settings.app.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=_user_response(user, org_name),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response):
    email = payload.email.strip().lower()
    org_name = payload.organization_name.strip()
    factory = get_session_factory()
    with factory.begin() as session:
        existing_user = session.scalar(select(User).where(func.lower(User.email) == email))
        if existing_user:
            raise HTTPException(status_code=409, detail="Email is already registered")

        existing_org = session.scalar(
            select(Organization).where(func.lower(Organization.name) == org_name.lower())
        )
        if existing_org:
            raise HTTPException(
                status_code=403,
                detail="Organization already exists; new users must be invited by an organization admin",
            )

        org = Organization(id=f"org_{uuid.uuid4().hex[:12]}", name=org_name)
        session.add(org)
        session.flush()

        user = User(
            id=f"usr_{uuid.uuid4().hex[:12]}",
            organization_id=org.id,
            email=email,
            name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            role="admin",
            is_active=True,
            last_login_at=datetime.now(timezone.utc),
        )
        session.add(user)
        session.flush()
        token_resp = _issue_session_tokens(
            session=session, response=response, user=user, org_name=org.name
        )
    seed_demo_crm_for_org(org.id)
    return token_resp


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, response: Response):
    email = payload.email.strip().lower()
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry_after = login_rate_limiter.check(f"{client_ip}:{email}")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Retry in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(select(User).where(func.lower(User.email) == email))
        now = datetime.now(timezone.utc)

        if user and user.locked_until:
            locked_until = ensure_utc(user.locked_until)
            if locked_until and locked_until > now:
                verify_password(payload.password, None)
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Account temporarily locked due to repeated failed login attempts",
                )

        if (
            not user
            or not verify_password(payload.password, user.password_hash)
            or not user.is_active
        ):
            if user:
                user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
                if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
                    user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
                session.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        org = session.scalar(select(Organization).where(Organization.id == user.organization_id))
        return _issue_session_tokens(
            session=session,
            response=response,
            user=user,
            org_name=org.name if org else user.organization_id,
        )


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
):
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh token missing")

    token_hash = hash_refresh_token(refresh_token)
    now = datetime.now(timezone.utc)
    factory = get_session_factory()
    with factory.begin() as session:
        record = session.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        if not record or record.revoked_at is not None:
            raise HTTPException(status_code=401, detail="Refresh token is invalid or revoked")
        expires_at = ensure_utc(record.expires_at)
        if not expires_at or expires_at <= now:
            raise HTTPException(status_code=401, detail="Refresh token has expired")

        user = session.scalar(select(User).where(User.id == record.user_id))
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User account inactive")

        record.revoked_at = now
        org = session.scalar(select(Organization).where(Organization.id == user.organization_id))
        return _issue_session_tokens(
            session=session,
            response=response,
            user=user,
            org_name=org.name if org else user.organization_id,
        )


@router.post("/logout")
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
):
    if refresh_token:
        token_hash = hash_refresh_token(refresh_token)
        factory = get_session_factory()
        with factory.begin() as session:
            record = session.scalar(
                select(RefreshToken).where(RefreshToken.token_hash == token_hash)
            )
            if record and record.revoked_at is None:
                record.revoked_at = datetime.now(timezone.utc)

    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/v1/auth")
    return {"status": "logged_out"}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: AuthUser = Depends(get_current_user)):
    factory = get_session_factory()
    with factory() as session:
        user = session.scalar(select(User).where(User.id == current_user.user_id))
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return _user_response(user, current_user.organization_name)


@router.patch("/me", response_model=UserResponse)
def update_me(payload: UserProfileUpdate, current_user: AuthUser = Depends(get_current_user)):
    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(select(User).where(User.id == current_user.user_id))
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        user.name = payload.full_name.strip()
        return _user_response(user, current_user.organization_name)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(select(User).where(User.id == current_user.user_id))
        if not user or not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        user.password_hash = hash_password(payload.new_password)
        return {"status": "password_updated"}


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def invite_user(
    payload: InviteUserRequest,
    current_user: AuthUser = Depends(require_role("admin")),
):
    email = payload.email.strip().lower()
    factory = get_session_factory()
    with factory.begin() as session:
        existing = session.scalar(select(User).where(func.lower(User.email) == email))
        if existing:
            raise HTTPException(status_code=409, detail="Email is already registered")
        user = User(
            id=f"usr_{uuid.uuid4().hex[:12]}",
            organization_id=current_user.organization_id,
            email=email,
            name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            role=payload.role,
            is_active=True,
        )
        session.add(user)
        session.flush()
        return _user_response(user, current_user.organization_name)
