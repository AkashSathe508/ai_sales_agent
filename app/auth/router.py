"""Authentication & organization team management API router."""

from __future__ import annotations

import secrets
import string
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, or_, select

from app.auth.deps import (
    AuthUser,
    get_current_user,
    get_current_user_allow_password_change,
    require_role,
)
from app.auth.rate_limit import login_rate_limiter
from app.auth.schemas import (
    ChangePasswordRequest,
    CreatedMemberResponse,
    InviteUserRequest,
    LoginRequest,
    MemberListResponse,
    MemberUpdateRequest,
    RegisterRequest,
    ResetMemberPasswordRequest,
    ResetMemberPasswordResponse,
    TeamAuditEntry,
    TeamAuditListResponse,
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
from app.database.models.orm_models import AuditLog, Organization, RefreshToken, User
from app.database.repositories.sql_crm_repository import seed_demo_crm_for_org

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "refresh_token"
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15

_TEMP_PW_LOWER = string.ascii_lowercase
_TEMP_PW_UPPER = string.ascii_uppercase
_TEMP_PW_DIGITS = string.digits
_TEMP_PW_SYMBOLS = "!@#$%&*"
_TEMP_PW_ALL = _TEMP_PW_LOWER + _TEMP_PW_UPPER + _TEMP_PW_DIGITS + _TEMP_PW_SYMBOLS


def _generate_temp_password(length: int = 16) -> str:
    chars = [
        secrets.choice(_TEMP_PW_UPPER),
        secrets.choice(_TEMP_PW_LOWER),
        secrets.choice(_TEMP_PW_DIGITS),
        secrets.choice(_TEMP_PW_SYMBOLS),
        *(secrets.choice(_TEMP_PW_ALL) for _ in range(max(length - 4, 8))),
    ]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _user_response(user: User, org_name: str) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.name,
        role=user.role,
        organization_id=user.organization_id,
        organization_name=org_name,
        is_active=user.is_active,
        must_change_password=bool(getattr(user, "must_change_password", False)),
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _revoke_user_refresh_tokens(session, user_id: str, now: datetime | None = None) -> int:
    ts = now or datetime.now(timezone.utc)
    tokens = session.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
    ).all()
    for tok in tokens:
        tok.revoked_at = ts
    return len(tokens)


def _record_member_audit(
    session,
    *,
    organization_id: str,
    actor_user_id: str,
    action: str,
    target_user_id: str,
    details: dict,
) -> None:
    session.add(
        AuditLog(
            id=f"aud_{uuid.uuid4().hex[:16]}",
            organization_id=organization_id,
            user_id=actor_user_id,
            action=action,
            entity_type="team_member",
            entity_id=target_user_id,
            details=details,
        )
    )


def _assert_not_last_active_admin(
    session,
    *,
    organization_id: str,
    target_user: User,
    next_role: str,
    next_active: bool,
) -> None:
    is_currently_active_admin = (target_user.role or "").lower() == "admin" and bool(
        target_user.is_active
    )
    will_remain_active_admin = (next_role or "").lower() == "admin" and bool(next_active)
    if is_currently_active_admin and not will_remain_active_admin:
        active_admins = session.scalars(
            select(User).where(
                User.organization_id == organization_id,
                func.lower(User.role) == "admin",
                User.is_active.is_(True),
            )
        ).all()
        if len(active_admins) <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot deactivate or demote the last active admin",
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
            must_change_password=False,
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
def get_me(current_user: AuthUser = Depends(get_current_user_allow_password_change)):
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
    response: Response,
    current_user: AuthUser = Depends(get_current_user_allow_password_change),
):
    now = datetime.now(timezone.utc)
    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(select(User).where(User.id == current_user.user_id))
        if not user or not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        if payload.current_password == payload.new_password:
            raise HTTPException(
                status_code=422, detail="New password must be different from your current password"
            )
        user.password_hash = hash_password(payload.new_password)
        user.must_change_password = False
        _revoke_user_refresh_tokens(session, user.id, now)
        _record_member_audit(
            session,
            organization_id=current_user.organization_id,
            actor_user_id=current_user.user_id,
            action="member_password_changed",
            target_user_id=user.id,
            details={"email": user.email, "self_service": True},
        )
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/v1/auth")
    return {"status": "password_updated", "must_change_password": False}


@router.get("/users", response_model=MemberListResponse)
def list_users(
    search: str | None = Query(default=None, max_length=120),
    role: Literal["admin", "manager", "rep"] | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    current_user: AuthUser = Depends(require_role("admin")),
):
    factory = get_session_factory()
    with factory() as session:
        stmt = select(User).where(User.organization_id == current_user.organization_id)
        if role:
            stmt = stmt.where(func.lower(User.role) == role.lower())
        if is_active is not None:
            stmt = stmt.where(User.is_active.is_(is_active))
        if search and search.strip():
            needle = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(func.lower(User.name).like(needle), func.lower(User.email).like(needle))
            )
        rows = session.scalars(stmt.order_by(User.created_at.desc(), User.name.asc())).all()
        members = [_user_response(u, current_user.organization_name) for u in rows]
        return MemberListResponse(members=members, total=len(members))


@router.get("/users/audit", response_model=TeamAuditListResponse)
def list_team_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: AuthUser = Depends(require_role("admin")),
):
    factory = get_session_factory()
    with factory() as session:
        rows = session.scalars(
            select(AuditLog)
            .where(
                AuditLog.organization_id == current_user.organization_id,
                AuditLog.entity_type == "team_member",
            )
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        ).all()
        logs = [
            TeamAuditEntry(
                id=row.id,
                action=row.action,
                actor_user_id=row.user_id,
                target_user_id=row.entity_id,
                details=row.details or {},
                created_at=row.created_at,
            )
            for row in rows
        ]
        return TeamAuditListResponse(logs=logs, total=len(logs))


@router.post("/users", response_model=CreatedMemberResponse, status_code=status.HTTP_201_CREATED)
def invite_user(
    payload: InviteUserRequest,
    current_user: AuthUser = Depends(require_role("admin")),
):
    email = payload.email.strip().lower()
    temp_password = (payload.password or "").strip() or _generate_temp_password()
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
            password_hash=hash_password(temp_password),
            role=payload.role,
            is_active=True,
            must_change_password=True,
        )
        session.add(user)
        session.flush()
        _record_member_audit(
            session,
            organization_id=current_user.organization_id,
            actor_user_id=current_user.user_id,
            action="member_created",
            target_user_id=user.id,
            details={"email": email, "role": user.role, "full_name": user.name},
        )
        base = _user_response(user, current_user.organization_name)
        return CreatedMemberResponse(**base.model_dump(), temporary_password=temp_password)


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user_member(
    user_id: str,
    payload: MemberUpdateRequest,
    current_user: AuthUser = Depends(require_role("admin")),
):
    now = datetime.now(timezone.utc)
    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(
            select(User).where(
                User.id == user_id, User.organization_id == current_user.organization_id
            )
        )
        if not user:
            raise HTTPException(status_code=404, detail="Team member not found")

        next_role = payload.role if payload.role is not None else user.role
        next_active = payload.is_active if payload.is_active is not None else user.is_active
        _assert_not_last_active_admin(
            session,
            organization_id=current_user.organization_id,
            target_user=user,
            next_role=next_role,
            next_active=next_active,
        )

        changes: dict = {}
        if payload.full_name is not None and payload.full_name.strip() != user.name:
            changes["full_name"] = {"from": user.name, "to": payload.full_name.strip()}
            user.name = payload.full_name.strip()
        if payload.role is not None and payload.role != user.role:
            changes["role"] = {"from": user.role, "to": payload.role}
            user.role = payload.role
        if payload.is_active is not None and payload.is_active != user.is_active:
            changes["is_active"] = {"from": user.is_active, "to": payload.is_active}
            user.is_active = payload.is_active
            if payload.is_active:
                user.failed_login_attempts = 0
                user.locked_until = None
            else:
                _revoke_user_refresh_tokens(session, user.id, now)

        if changes:
            action = "member_updated"
            if "is_active" in changes and changes["is_active"]["to"] is False:
                action = "member_deactivated"
            elif "is_active" in changes and changes["is_active"]["to"] is True:
                action = "member_reactivated"
            elif "role" in changes:
                action = "member_role_changed"
            _record_member_audit(
                session,
                organization_id=current_user.organization_id,
                actor_user_id=current_user.user_id,
                action=action,
                target_user_id=user.id,
                details={"email": user.email, "changes": changes},
            )
        return _user_response(user, current_user.organization_name)


@router.post("/users/{user_id}/deactivate", response_model=UserResponse)
def deactivate_user_member(
    user_id: str,
    current_user: AuthUser = Depends(require_role("admin")),
):
    now = datetime.now(timezone.utc)
    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(
            select(User).where(
                User.id == user_id, User.organization_id == current_user.organization_id
            )
        )
        if not user:
            raise HTTPException(status_code=404, detail="Team member not found")

        _assert_not_last_active_admin(
            session,
            organization_id=current_user.organization_id,
            target_user=user,
            next_role=user.role,
            next_active=False,
        )

        if user.is_active:
            user.is_active = False
            revoked_count = _revoke_user_refresh_tokens(session, user.id, now)
            _record_member_audit(
                session,
                organization_id=current_user.organization_id,
                actor_user_id=current_user.user_id,
                action="member_deactivated",
                target_user_id=user.id,
                details={"email": user.email, "revoked_tokens": revoked_count},
            )
        return _user_response(user, current_user.organization_name)


@router.post("/users/{user_id}/reactivate", response_model=UserResponse)
def reactivate_user_member(
    user_id: str,
    current_user: AuthUser = Depends(require_role("admin")),
):
    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(
            select(User).where(
                User.id == user_id, User.organization_id == current_user.organization_id
            )
        )
        if not user:
            raise HTTPException(status_code=404, detail="Team member not found")

        if not user.is_active:
            user.is_active = True
            user.failed_login_attempts = 0
            user.locked_until = None
            _record_member_audit(
                session,
                organization_id=current_user.organization_id,
                actor_user_id=current_user.user_id,
                action="member_reactivated",
                target_user_id=user.id,
                details={"email": user.email},
            )
        return _user_response(user, current_user.organization_name)


@router.post("/users/{user_id}/reset-password", response_model=ResetMemberPasswordResponse)
def reset_user_password(
    user_id: str,
    payload: ResetMemberPasswordRequest | None = None,
    current_user: AuthUser = Depends(require_role("admin")),
):
    now = datetime.now(timezone.utc)
    temp_password = (
        (payload.new_password or "").strip() if payload and payload.new_password else ""
    ) or _generate_temp_password()
    factory = get_session_factory()
    with factory.begin() as session:
        user = session.scalar(
            select(User).where(
                User.id == user_id, User.organization_id == current_user.organization_id
            )
        )
        if not user:
            raise HTTPException(status_code=404, detail="Team member not found")

        user.password_hash = hash_password(temp_password)
        user.must_change_password = True
        user.failed_login_attempts = 0
        user.locked_until = None
        revoked_count = _revoke_user_refresh_tokens(session, user.id, now)
        _record_member_audit(
            session,
            organization_id=current_user.organization_id,
            actor_user_id=current_user.user_id,
            action="member_password_reset",
            target_user_id=user.id,
            details={"email": user.email, "revoked_tokens": revoked_count},
        )
        return ResetMemberPasswordResponse(
            user=_user_response(user, current_user.organization_name),
            temporary_password=temp_password,
        )
