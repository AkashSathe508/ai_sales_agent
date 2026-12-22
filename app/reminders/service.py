"""Deterministic business service for Reminder lifecycle, timezone conversion, and recurrence."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta
from dateutil.rrule import rrulestr

from app.reminders.models import (
    Reminder,
    ReminderChannel,
    ReminderEntityType,
    ReminderPriority,
    ReminderSource,
    ReminderStatus,
    ReminderType,
)
from app.reminders.repository import ReminderRepository
from app.reminders.schemas import (
    NotificationListResponse,
    NotificationResponse,
    ReminderCreate,
    ReminderListResponse,
    ReminderResponse,
    ReminderSnoozeRequest,
    ReminderSummaryResponse,
    ReminderUpdate,
    ensure_utc_dt,
)

_MANAGER_ROLES = {"admin", "manager"}


def format_due_local(due_utc: datetime, tz_name: str = "Asia/Kolkata") -> str:
    utc = (
        due_utc.replace(tzinfo=timezone.utc)
        if due_utc.tzinfo is None
        else due_utc.astimezone(timezone.utc)
    )
    local_dt = utc.astimezone(ZoneInfo(tz_name or "Asia/Kolkata"))
    return local_dt.strftime("%Y-%m-%d %H:%M %Z")


def compute_next_occurrence(
    current_due_utc: datetime, recurrence_rule: str, tz_name: str
) -> datetime | None:
    """Compute next recurring due timestamp in local wall-clock time and return UTC."""
    rule = (recurrence_rule or "").strip().upper()
    if not rule:
        return None
    utc = (
        current_due_utc.replace(tzinfo=timezone.utc)
        if current_due_utc.tzinfo is None
        else current_due_utc.astimezone(timezone.utc)
    )
    tz = ZoneInfo(tz_name or "Asia/Kolkata")
    local_dt = utc.astimezone(tz)

    if rule == "DAILY":
        next_local = local_dt + timedelta(days=1)
    elif rule == "WEEKLY":
        next_local = local_dt + timedelta(weeks=1)
    elif rule == "MONTHLY":
        next_local = local_dt + relativedelta(months=+1)
    else:
        naive_local = local_dt.replace(tzinfo=None)
        parsed_rule = rrulestr(rule, dtstart=naive_local)
        next_naive = parsed_rule.after(naive_local, inc=False)
        if next_naive is None:
            return None
        next_local = next_naive.replace(tzinfo=tz)

    return next_local.astimezone(timezone.utc)


def to_reminder_response(row: Reminder) -> ReminderResponse:
    now = datetime.now(timezone.utc)
    due_utc = (
        row.due_at.replace(tzinfo=timezone.utc)
        if row.due_at.tzinfo is None
        else row.due_at.astimezone(timezone.utc)
    )
    snoozed_utc = (
        (
            row.snoozed_until.replace(tzinfo=timezone.utc)
            if row.snoozed_until.tzinfo is None
            else row.snoozed_until.astimezone(timezone.utc)
        )
        if row.snoozed_until
        else None
    )
    eff_due = snoozed_utc if row.status == ReminderStatus.SNOOZED.value and snoozed_utc else due_utc
    is_overdue = (
        row.status in {ReminderStatus.PENDING.value, ReminderStatus.SNOOZED.value} and eff_due < now
    )

    return ReminderResponse(
        id=row.id,
        tenant_id=row.tenant_id,
        user_id=row.user_id,
        created_by=row.created_by,
        title=row.title,
        description=row.description,
        type=ReminderType(row.type),
        due_at=due_utc,
        due_at_local=format_due_local(due_utc, row.timezone),
        timezone=row.timezone,
        status=ReminderStatus(row.status),
        priority=ReminderPriority(row.priority),
        channel=ReminderChannel(row.channel),
        recurrence_rule=row.recurrence_rule,
        snoozed_until=snoozed_utc,
        completed_at=row.completed_at,
        related_entity_type=(
            ReminderEntityType(row.related_entity_type) if row.related_entity_type else None
        ),
        related_entity_id=row.related_entity_id,
        source=ReminderSource(row.source),
        dedupe_key=row.dedupe_key,
        attempts=row.attempts,
        last_error=row.last_error,
        created_at=row.created_at,
        updated_at=row.updated_at,
        is_overdue=is_overdue,
    )


class ReminderService:
    """Orchestrates validated CRUD, snooze/complete/cancel transitions, and recurrence."""

    def __init__(self, repo: ReminderRepository | None = None) -> None:
        self._repo = repo or ReminderRepository()

    @staticmethod
    def is_manager(role: str | None) -> bool:
        return (role or "").strip().lower() in _MANAGER_ROLES

    def create_reminder(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
        payload: ReminderCreate,
    ) -> ReminderResponse:
        owner_id = (
            payload.user_id if (payload.user_id and self.is_manager(actor_role)) else actor_id
        )
        fields = {
            "title": payload.title,
            "description": payload.description,
            "type": payload.type.value,
            "due_at": ensure_utc_dt(payload.due_at, payload.timezone),
            "timezone": payload.timezone,
            "status": ReminderStatus.PENDING.value,
            "priority": payload.priority.value,
            "channel": payload.channel.value,
            "recurrence_rule": payload.recurrence_rule,
            "related_entity_type": payload.related_entity_type.value
            if payload.related_entity_type
            else None,
            "related_entity_id": payload.related_entity_id,
            "source": payload.source.value,
            "dedupe_key": payload.dedupe_key,
            "attempts": 0,
        }
        row = self._repo.create(
            tenant_id=tenant_id,
            user_id=owner_id,
            created_by=actor_id,
            fields=fields,
        )
        return to_reminder_response(row)

    def get_reminder(
        self,
        reminder_id: str,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
    ) -> ReminderResponse | None:
        row = self._repo.get(
            reminder_id,
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
        )
        return to_reminder_response(row) if row else None

    def list(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
        owner_filter: str | None = None,
        status: str | None = None,
        reminder_type: str | None = None,
        priority: str | None = None,
        entity_id: str | None = None,
        due_from: datetime | None = None,
        due_to: datetime | None = None,
        search: str | None = None,
        sort_by: str = "due_at",
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 20,
    ) -> ReminderListResponse:
        rows, total = self._repo.list(
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
            owner_filter=owner_filter,
            status=status,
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
        return ReminderListResponse(
            items=[to_reminder_response(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def summary(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
        tz_name: str = "Asia/Kolkata",
    ) -> ReminderSummaryResponse:
        counts = self._repo.summary(
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
            tz_name=tz_name,
        )
        return ReminderSummaryResponse(**counts)

    def update(
        self,
        reminder_id: str,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
        payload: ReminderUpdate,
    ) -> ReminderResponse | None:
        existing = self._repo.get(
            reminder_id,
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
        )
        if not existing:
            return None

        raw = payload.model_dump(exclude_unset=True)
        tz = raw.get("timezone") or existing.timezone
        if "due_at" in raw and raw["due_at"] is not None:
            raw["due_at"] = ensure_utc_dt(raw["due_at"], tz)
            # Re-editing due date on a failed/snoozed reminder re-arms it
            if existing.status in {ReminderStatus.SNOOZED.value, ReminderStatus.FAILED.value}:
                raw["status"] = ReminderStatus.PENDING.value
                raw["snoozed_until"] = None
                raw["next_retry_at"] = None
                raw["attempts"] = 0
                raw["last_error"] = None
        for enum_key in ("priority", "channel", "related_entity_type"):
            if enum_key in raw and raw[enum_key] is not None and hasattr(raw[enum_key], "value"):
                raw[enum_key] = raw[enum_key].value

        row = self._repo.update_with_audit(
            reminder_id,
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
            actor_id=actor_id,
            action="UPDATED",
            updates=raw,
        )
        return to_reminder_response(row) if row else None

    def snooze(
        self,
        reminder_id: str,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
        req: ReminderSnoozeRequest,
    ) -> ReminderResponse | None:
        now = datetime.now(timezone.utc)
        snooze_until = (
            req.until if req.until is not None else now + timedelta(minutes=int(req.minutes or 60))
        )
        row = self._repo.update_with_audit(
            reminder_id,
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
            actor_id=actor_id,
            action="SNOOZED",
            updates={
                "status": ReminderStatus.SNOOZED.value,
                "snoozed_until": snooze_until,
                "processing_token": None,
                "next_retry_at": None,
            },
        )
        return to_reminder_response(row) if row else None

    def complete(
        self,
        reminder_id: str,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
    ) -> ReminderResponse | None:
        now = datetime.now(timezone.utc)
        row = self._repo.update_with_audit(
            reminder_id,
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
            actor_id=actor_id,
            action="COMPLETED",
            updates={
                "status": ReminderStatus.DONE.value,
                "completed_at": now,
                "processing_token": None,
                "next_retry_at": None,
            },
        )
        return to_reminder_response(row) if row else None

    def cancel(
        self,
        reminder_id: str,
        *,
        tenant_id: str,
        actor_id: str,
        actor_role: str,
    ) -> ReminderResponse | None:
        row = self._repo.update_with_audit(
            reminder_id,
            tenant_id=tenant_id,
            user_id=actor_id,
            is_manager=self.is_manager(actor_role),
            actor_id=actor_id,
            action="CANCELLED",
            updates={
                "status": ReminderStatus.CANCELLED.value,
                "processing_token": None,
                "next_retry_at": None,
            },
        )
        return to_reminder_response(row) if row else None

    def get_due_batch(
        self,
        *,
        batch_size: int = 100,
        now_utc: datetime | None = None,
        worker_token: str | None = None,
    ) -> list[Reminder]:
        return self._repo.claim_due_batch(
            batch_size=batch_size,
            now_utc=now_utc,
            worker_token=worker_token,
        )

    def mark_sent(self, reminder: Reminder) -> tuple[Reminder | None, Reminder | None]:
        next_fields: dict[str, Any] | None = None
        if reminder.recurrence_rule:
            next_due = compute_next_occurrence(
                reminder.due_at, reminder.recurrence_rule, reminder.timezone
            )
            if next_due is not None:
                next_fields = {
                    "tenant_id": reminder.tenant_id,
                    "user_id": reminder.user_id,
                    "created_by": reminder.created_by,
                    "title": reminder.title,
                    "description": reminder.description,
                    "type": reminder.type,
                    "due_at": next_due,
                    "timezone": reminder.timezone,
                    "status": ReminderStatus.PENDING.value,
                    "priority": reminder.priority,
                    "channel": reminder.channel,
                    "recurrence_rule": reminder.recurrence_rule,
                    "related_entity_type": reminder.related_entity_type,
                    "related_entity_id": reminder.related_entity_id,
                    "source": reminder.source,
                    "attempts": 0,
                }
        return self._repo.mark_sent(reminder.id, next_occurrence_fields=next_fields)

    def mark_failed(
        self,
        reminder_id: str,
        *,
        error_msg: str,
        attempts_so_far: int = 0,
        max_retries: int = 3,
    ) -> Reminder | None:
        backoff_seconds = min(900, 60 * (2 ** max(0, attempts_so_far)))
        next_retry = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
        return self._repo.mark_failed_attempt(
            reminder_id,
            error_msg=error_msg,
            max_retries=max_retries,
            next_retry_at=next_retry,
        )

    def list_notifications(
        self,
        *,
        tenant_id: str,
        user_id: str,
        unread_only: bool = False,
        limit: int = 20,
    ) -> NotificationListResponse:
        rows, unread_count, total = self._repo.list_notifications(
            tenant_id=tenant_id,
            user_id=user_id,
            unread_only=unread_only,
            limit=limit,
        )
        return NotificationListResponse(
            items=[
                NotificationResponse(
                    id=n.id,
                    tenant_id=n.tenant_id,
                    user_id=n.user_id,
                    reminder_id=n.reminder_id,
                    title=n.title,
                    body=n.body,
                    related_entity_type=n.related_entity_type,
                    related_entity_id=n.related_entity_id,
                    is_read=n.is_read,
                    created_at=n.created_at,
                )
                for n in rows
            ],
            unread_count=unread_count,
            total=total,
        )

    def mark_notification_read(
        self, notification_id: str, *, tenant_id: str, user_id: str
    ) -> NotificationResponse | None:
        n = self._repo.mark_notification_read(notification_id, tenant_id=tenant_id, user_id=user_id)
        if not n:
            return None
        return NotificationResponse(
            id=n.id,
            tenant_id=n.tenant_id,
            user_id=n.user_id,
            reminder_id=n.reminder_id,
            title=n.title,
            body=n.body,
            related_entity_type=n.related_entity_type,
            related_entity_id=n.related_entity_id,
            is_read=n.is_read,
            created_at=n.created_at,
        )

    def mark_all_notifications_read(self, *, tenant_id: str, user_id: str) -> int:
        return self._repo.mark_all_notifications_read(tenant_id=tenant_id, user_id=user_id)
