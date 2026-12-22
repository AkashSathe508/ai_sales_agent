"""Pydantic v2 validation schemas and sanitization helpers for the Reminder subsystem."""
from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dateutil.rrule import rrulestr
from pydantic import BaseModel, Field, field_validator, model_validator

from app.reminders.models import (
    ReminderChannel,
    ReminderEntityType,
    ReminderPriority,
    ReminderSource,
    ReminderStatus,
    ReminderType,
)

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_reminder_text(text: str | None, *, max_len: int = 200) -> str:
    """Strip HTML tags and control characters from user-supplied text."""
    if text is None:
        return ""
    cleaned = _CONTROL_RE.sub("", str(text))
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = html.unescape(cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].strip()
    return cleaned


def validate_timezone_name(tz_name: str | None) -> str:
    tz = (tz_name or "Asia/Kolkata").strip()
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, Exception) as exc:
        raise ValueError(f"Unsupported timezone: {tz}") from exc
    return tz


def ensure_utc_dt(dt: datetime, tz_name: str = "Asia/Kolkata") -> datetime:
    """Normalize naive or aware datetime into UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(tz_name))
    return dt.astimezone(timezone.utc)


def validate_recurrence_rule(rule: str | None) -> str | None:
    if rule is None:
        return None
    cleaned = rule.strip().upper()
    if not cleaned:
        return None
    if cleaned in {"DAILY", "WEEKLY", "MONTHLY"}:
        return cleaned
    try:
        rrulestr(cleaned, dtstart=datetime.now(timezone.utc))
    except Exception as exc:
        raise ValueError("recurrence_rule must be DAILY, WEEKLY, MONTHLY, or a valid RRULE") from exc
    return cleaned


class ReminderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    type: ReminderType = ReminderType.MANUAL
    due_at: datetime
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    priority: ReminderPriority = ReminderPriority.MEDIUM
    channel: ReminderChannel = ReminderChannel.IN_APP
    recurrence_rule: str | None = Field(default=None, max_length=256)
    related_entity_type: ReminderEntityType | None = None
    related_entity_id: str | None = Field(default=None, max_length=128)
    source: ReminderSource = ReminderSource.USER
    dedupe_key: str | None = Field(default=None, max_length=256)
    user_id: str | None = Field(default=None, max_length=64)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        cleaned = sanitize_reminder_text(v, max_len=200)
        if not cleaned:
            raise ValueError("title cannot be empty")
        return cleaned

    @field_validator("description")
    @classmethod
    def _clean_desc(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = sanitize_reminder_text(v, max_len=2000)
        return cleaned or None

    @field_validator("timezone")
    @classmethod
    def _check_tz(cls, v: str) -> str:
        return validate_timezone_name(v)

    @field_validator("recurrence_rule")
    @classmethod
    def _check_rrule(cls, v: str | None) -> str | None:
        return validate_recurrence_rule(v)

    @model_validator(mode="after")
    def _validate_due_in_future(self) -> "ReminderCreate":
        utc_due = ensure_utc_dt(self.due_at, self.timezone)
        self.due_at = utc_due
        if self.source != ReminderSource.SYSTEM_RULE:
            # Allow 30s clock skew cushion on immediate UI/chat submissions
            if utc_due < datetime.now(timezone.utc) - timedelta(seconds=30):
                raise ValueError("due_at must be in the future")
        return self


class ReminderUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    due_at: datetime | None = None
    timezone: str | None = Field(default=None, max_length=64)
    priority: ReminderPriority | None = None
    channel: ReminderChannel | None = None
    recurrence_rule: str | None = Field(default=None, max_length=256)
    related_entity_type: ReminderEntityType | None = None
    related_entity_id: str | None = Field(default=None, max_length=128)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = sanitize_reminder_text(v, max_len=200)
        if not cleaned:
            raise ValueError("title cannot be empty")
        return cleaned

    @field_validator("description")
    @classmethod
    def _clean_desc(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = sanitize_reminder_text(v, max_len=2000)
        return cleaned or None

    @field_validator("timezone")
    @classmethod
    def _check_tz(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return validate_timezone_name(v)

    @field_validator("recurrence_rule")
    @classmethod
    def _check_rrule(cls, v: str | None) -> str | None:
        return validate_recurrence_rule(v)


class ReminderSnoozeRequest(BaseModel):
    minutes: int | None = Field(default=None, ge=1, le=43200)  # max 30 days
    until: datetime | None = None

    @model_validator(mode="after")
    def _validate_choice(self) -> "ReminderSnoozeRequest":
        if self.minutes is None and self.until is None:
            raise ValueError("Either 'minutes' or 'until' must be provided")
        if self.minutes is not None and self.until is not None:
            raise ValueError("Provide either 'minutes' or 'until', not both")
        if self.until is not None:
            utc_until = ensure_utc_dt(self.until)
            now = datetime.now(timezone.utc)
            if utc_until <= now:
                raise ValueError("Snooze 'until' must be in the future")
            if utc_until > now + timedelta(days=30):
                raise ValueError("Cannot snooze more than 30 days into the future")
            self.until = utc_until
        return self


class ReminderResponse(BaseModel):
    id: str
    tenant_id: str
    user_id: str
    created_by: str
    title: str
    description: str | None = None
    type: ReminderType
    due_at: datetime
    due_at_local: str
    timezone: str
    status: ReminderStatus
    priority: ReminderPriority
    channel: ReminderChannel
    recurrence_rule: str | None = None
    snoozed_until: datetime | None = None
    completed_at: datetime | None = None
    related_entity_type: ReminderEntityType | None = None
    related_entity_id: str | None = None
    source: ReminderSource
    dedupe_key: str | None = None
    attempts: int
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime
    is_overdue: bool = False


class ReminderListResponse(BaseModel):
    items: list[ReminderResponse]
    total: int
    page: int
    page_size: int


class ReminderSummaryResponse(BaseModel):
    overdue: int
    due_today: int
    upcoming_7d: int
    total_pending: int


class NotificationResponse(BaseModel):
    id: str
    tenant_id: str
    user_id: str
    reminder_id: str
    title: str
    body: str
    related_entity_type: str | None = None
    related_entity_id: str | None = None
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    unread_count: int
    total: int


class ParsedReminderExtraction(BaseModel):
    """Structured extraction schema produced by LLM or fallback parser."""

    title: str = Field(..., min_length=1, max_length=200)
    time_text: str | None = Field(default=None, max_length=120)
    entity_hint: str | None = Field(default=None, max_length=120)
    priority: ReminderPriority = ReminderPriority.MEDIUM
    recurrence_rule: str | None = Field(default=None, max_length=64)
