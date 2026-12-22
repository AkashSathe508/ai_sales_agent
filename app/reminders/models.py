"""SQLAlchemy ORM models and enums for Reminders, Notifications, and Audit logs."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ReminderType(str, Enum):
    MANUAL = "MANUAL"
    PROPOSAL_FOLLOWUP = "PROPOSAL_FOLLOWUP"
    QUOTE_EXPIRY = "QUOTE_EXPIRY"
    MEETING_PREP = "MEETING_PREP"
    DEAL_STALE = "DEAL_STALE"
    APPROVAL_PENDING = "APPROVAL_PENDING"


class ReminderStatus(str, Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    DONE = "DONE"
    SNOOZED = "SNOOZED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class ReminderPriority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class ReminderChannel(str, Enum):
    IN_APP = "IN_APP"
    EMAIL = "EMAIL"
    BOTH = "BOTH"


class ReminderEntityType(str, Enum):
    DEAL = "DEAL"
    PROPOSAL = "PROPOSAL"
    QUOTATION = "QUOTATION"
    MEETING = "MEETING"
    CLIENT = "CLIENT"


class ReminderSource(str, Enum):
    USER = "USER"
    CHAT = "CHAT"
    SYSTEM_RULE = "SYSTEM_RULE"


class Reminder(Base):
    """Scheduled follow-up reminder stored in UTC with multi-tenant isolation."""

    __tablename__ = "reminders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    type: Mapped[str] = mapped_column(String(32), nullable=False, default=ReminderType.MANUAL.value)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ReminderStatus.PENDING.value
    )
    priority: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ReminderPriority.MEDIUM.value
    )
    channel: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ReminderChannel.IN_APP.value
    )
    recurrence_rule: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    snoozed_until: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    related_entity_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    related_entity_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ReminderSource.USER.value
    )

    dedupe_key: Mapped[Optional[str]] = mapped_column(String(256), nullable=True, unique=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    processing_token: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    __table_args__ = (
        Index("ix_reminders_status_due_at", "status", "due_at"),
        Index("ix_reminders_user_status", "user_id", "status"),
        Index("ix_reminders_tenant_id", "tenant_id"),
    )


class Notification(Base):
    """In-app notification generated when a reminder triggers."""

    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reminder_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reminders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    related_entity_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    related_entity_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    __table_args__ = (
        Index("ix_notifications_tenant_user_read", "tenant_id", "user_id", "is_read"),
    )


class ReminderAudit(Base):
    """Immutable audit trail for reminder lifecycle transitions."""

    __tablename__ = "reminder_audit"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    reminder_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reminders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    old_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
