"""FastAPI routers for Reminders, Notifications, and Scheduler Health."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.deps import AuthUser, get_current_user
from app.auth.rate_limit import SlidingWindowRateLimiter
from app.config.settings import get_settings
from app.reminders.scheduler import get_reminder_scheduler
from app.reminders.schemas import (
    NotificationListResponse,
    NotificationResponse,
    ReminderCreate,
    ReminderListResponse,
    ReminderResponse,
    ReminderSnoozeRequest,
    ReminderSummaryResponse,
    ReminderUpdate,
)
from app.reminders.service import ReminderService

router = APIRouter(tags=["Reminders"])
health_router = APIRouter(tags=["Health"])

_reminder_create_limiter = SlidingWindowRateLimiter(
    max_attempts=get_settings().reminders.rate_limit_per_minute,
    window_seconds=60,
)


def _service() -> ReminderService:
    return ReminderService()


@router.post("/reminders", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
def create_reminder(
    payload: ReminderCreate,
    current_user: AuthUser = Depends(get_current_user),
):
    rate_key = f"{current_user.organization_id}:{current_user.user_id}"
    allowed, retry_after = _reminder_create_limiter.check(rate_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Reminder creation rate limit exceeded; retry in {retry_after}s",
            headers={"Retry-After": str(retry_after)},
        )
    return _service().create_reminder(
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
        payload=payload,
    )


@router.get("/reminders/summary", response_model=ReminderSummaryResponse)
def get_reminders_summary(
    timezone: str = Query(default="Asia/Kolkata", max_length=64),
    current_user: AuthUser = Depends(get_current_user),
):
    return _service().summary(
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
        tz_name=timezone,
    )


@router.get("/reminders", response_model=ReminderListResponse)
def list_reminders(
    status_filter: str | None = Query(default=None, alias="status"),
    reminder_type: str | None = Query(default=None, alias="type"),
    priority: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    owner_id: str | None = Query(default=None),
    due_from: datetime | None = Query(default=None),
    due_to: datetime | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    sort_by: Literal["due_at", "created_at", "priority"] = Query(default="due_at"),
    sort_dir: Literal["asc", "desc"] = Query(default="asc"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user),
):
    return _service().list(
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
        owner_filter=owner_id,
        status=status_filter,
        reminder_type=reminder_type,
        priority=priority,
        entity_id=entity_id,
        due_from=due_from,
        due_to=due_to,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/reminders/{reminder_id}", response_model=ReminderResponse)
def get_reminder(
    reminder_id: str,
    current_user: AuthUser = Depends(get_current_user),
):
    item = _service().get_reminder(
        reminder_id,
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
    )
    if not item:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return item


@router.patch("/reminders/{reminder_id}", response_model=ReminderResponse)
def update_reminder(
    reminder_id: str,
    payload: ReminderUpdate,
    current_user: AuthUser = Depends(get_current_user),
):
    updated = _service().update(
        reminder_id,
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
        payload=payload,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return updated


@router.post("/reminders/{reminder_id}/snooze", response_model=ReminderResponse)
def snooze_reminder(
    reminder_id: str,
    payload: ReminderSnoozeRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    snoozed = _service().snooze(
        reminder_id,
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
        req=payload,
    )
    if not snoozed:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return snoozed


@router.post("/reminders/{reminder_id}/complete", response_model=ReminderResponse)
def complete_reminder(
    reminder_id: str,
    current_user: AuthUser = Depends(get_current_user),
):
    completed = _service().complete(
        reminder_id,
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
    )
    if not completed:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return completed


@router.delete("/reminders/{reminder_id}", response_model=ReminderResponse)
def cancel_reminder(
    reminder_id: str,
    current_user: AuthUser = Depends(get_current_user),
):
    cancelled = _service().cancel(
        reminder_id,
        tenant_id=current_user.organization_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
    )
    if not cancelled:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return cancelled


@router.get("/notifications", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user),
):
    return _service().list_notifications(
        tenant_id=current_user.organization_id,
        user_id=current_user.user_id,
        unread_only=unread_only,
        limit=limit,
    )


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: str,
    current_user: AuthUser = Depends(get_current_user),
):
    updated = _service().mark_notification_read(
        notification_id,
        tenant_id=current_user.organization_id,
        user_id=current_user.user_id,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Notification not found")
    return updated


@router.post("/notifications/read-all")
def mark_all_notifications_read(current_user: AuthUser = Depends(get_current_user)):
    count = _service().mark_all_notifications_read(
        tenant_id=current_user.organization_id,
        user_id=current_user.user_id,
    )
    return {"marked_read": count}


@health_router.get("/health/scheduler")
def scheduler_health():
    return get_reminder_scheduler().get_health()
