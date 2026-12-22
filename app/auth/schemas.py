"""Pydantic schemas for authentication and team member management."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=256)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=256)
    organization_name: str = Field(..., min_length=2, max_length=256)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=256)
    password: str = Field(..., min_length=1, max_length=128)


class InviteUserRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=256)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=256)
    role: Literal["admin", "manager", "rep"] = "rep"


class MemberUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=256)
    role: Literal["admin", "manager", "rep"] | None = None
    is_active: bool | None = None


class ResetMemberPasswordRequest(BaseModel):
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


class UserProfileUpdate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=256)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    organization_id: str
    organization_name: str
    is_active: bool
    must_change_password: bool = False
    created_at: datetime | None = None
    last_login_at: datetime | None = None


class CreatedMemberResponse(UserResponse):
    temporary_password: str


class ResetMemberPasswordResponse(BaseModel):
    user: UserResponse
    temporary_password: str


class MemberListResponse(BaseModel):
    members: list[UserResponse]
    total: int


class TeamAuditEntry(BaseModel):
    id: str
    action: str
    actor_user_id: str | None = None
    target_user_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None


class TeamAuditListResponse(BaseModel):
    logs: list[TeamAuditEntry]
    total: int


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
