"""SQLAlchemy repository for Reminders, Notifications, and Audit logs with tenant & RBAC scoping."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, desc, func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.database.api_store import get_session_factory
from app.reminders.models import (
    Notification,
    Reminder,
    ReminderAudit,
    ReminderStatus,
)


def _normalize_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def reminder_snapshot(row: Reminder) -> dict[str, Any]:
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "user_id": row.user_id,
        "title": row.title,
        "type": row.type,
        "due_at": row.due_at.isoformat() if row.due_at else None,
        "timezone": row.timezone,
        "status": row.status,
        "priority": row.priority,
        "channel": row.channel,
        "recurrence_rule": row.recurrence_rule,
        "snoozed_until": row.snoozed_until.isoformat() if row.snoozed_until else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        "related_entity_type": row.related_entity_type,
        "related_entity_id": row.related_entity_id,
        "attempts": row.attempts,
        "last_error": row.last_error,
    }


class ReminderRepository:
    """Data-access layer enforcing tenant boundaries and safe batch claiming."""

    def _access_conditions(
        self,
        *,
        tenant_id: str,
        user_id: str,
        is_manager: bool,
        owner_filter: str | None = None,
    ) -> list[Any]:
        conds = [Reminder.tenant_id == tenant_id]
        if is_manager:
            if owner_filter:
                conds.append(Reminder.user_id == owner_filter)
        else:
            conds.append(Reminder.user_id == user_id)
        return conds

    def create(
        self,
        *,
        tenant_id: str,
        user_id: str,
        created_by: str,
        fields: dict[str, Any],
    ) -> Reminder:
        factory = get_session_factory()
        with factory.begin() as session:
            dedupe_key = fields.get("dedupe_key")
            if dedupe_key:
                existing = session.scalar(
                    select(Reminder).where(Reminder.dedupe_key == dedupe_key)
                )
                if existing:
                    return existing

            row = Reminder(
                id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                user_id=user_id,
                created_by=created_by,
                **fields,
            )
            session.add(row)
            try:
                session.flush()
            except IntegrityError:
                session.rollback()
                if dedupe_key:
                    existing = session.scalar(
                        select(Reminder).where(Reminder.dedupe_key == dedupe_key)
                    )
                    if existing:
                        return existing
                raise
            session.add(
                ReminderAudit(
                    id=str(uuid.uuid4()),
                    reminder_id=row.id,
                    actor_id=created_by,
                    action="CREATED",
                    old_json=None,
                    new_json=reminder_snapshot(row),
                )
            )
            return row

    def get(
        self,
        reminder_id: str,
        *,
        tenant_id: str,
        user_id: str,
        is_manager: bool,
    ) -> Reminder | None:
        factory = get_session_factory()
        with factory() as session:
            conds = [
                Reminder.id == reminder_id,
                *self._access_conditions(
                    tenant_id=tenant_id, user_id=user_id, is_manager=is_manager
                ),
            ]
            return session.scalar(select(Reminder).where(*conds))

    def get_by_id_internal(self, reminder_id: str) -> Reminder | None:
        factory = get_session_factory()
        with factory() as session:
            return session.get(Reminder, reminder_id)

    def list(
        self,
        *,
        tenant_id: str,
        user_id: str,
        is_manager: bool,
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
    ) -> tuple[list[Reminder], int]:
        factory = get_session_factory()
        with factory() as session:
            conds = self._access_conditions(
                tenant_id=tenant_id,
                user_id=user_id,
                is_manager=is_manager,
                owner_filter=owner_filter,
            )
            if status:
                conds.append(Reminder.status == status.upper())
            if reminder_type:
                conds.append(Reminder.type == reminder_type.upper())
            if priority:
                conds.append(Reminder.priority == priority.upper())
            if entity_id:
                conds.append(Reminder.related_entity_id == entity_id)
            if due_from:
                conds.append(Reminder.due_at >= _normalize_utc(due_from))
            if due_to:
                conds.append(Reminder.due_at <= _normalize_utc(due_to))
            if search:
                like_val = f"%{search.strip()}%"
                conds.append(
                    or_(
                        Reminder.title.ilike(like_val),
                        Reminder.description.ilike(like_val),
                        Reminder.related_entity_id.ilike(like_val),
                    )
                )

            total = session.scalar(select(func.count()).select_from(Reminder).where(*conds)) or 0
            sort_col = {
                "due_at": Reminder.due_at,
                "created_at": Reminder.created_at,
                "priority": case(
                    (Reminder.priority == "HIGH", 1),
                    (Reminder.priority == "MEDIUM", 2),
                    else_=3,
                ),
            }.get(sort_by, Reminder.due_at)
            order_clause = desc(sort_col) if sort_dir.lower() == "desc" else sort_col.asc()

            offset = max(0, (page - 1) * page_size)
            rows = list(
                session.scalars(
                    select(Reminder)
                    .where(*conds)
                    .order_by(order_clause, Reminder.created_at.desc())
                    .offset(offset)
                    .limit(page_size)
                ).all()
            )
            return rows, int(total)

    def summary(
        self,
        *,
        tenant_id: str,
        user_id: str,
        is_manager: bool,
        tz_name: str = "Asia/Kolkata",
        now_utc: datetime | None = None,
    ) -> dict[str, int]:
        now = _normalize_utc(now_utc) or datetime.now(timezone.utc)
        tz = ZoneInfo(tz_name)
        local_now = now.astimezone(tz)
        local_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        local_end_today = local_start + timedelta(days=1)
        local_end_7d = local_start + timedelta(days=7)

        utc_end_today = local_end_today.astimezone(timezone.utc)
        utc_end_7d = local_end_7d.astimezone(timezone.utc)

        factory = get_session_factory()
        with factory() as session:
            conds = self._access_conditions(
                tenant_id=tenant_id, user_id=user_id, is_manager=is_manager
            )
            active_statuses = (ReminderStatus.PENDING.value, ReminderStatus.SNOOZED.value)
            rows = list(
                session.scalars(
                    select(Reminder).where(*conds, Reminder.status.in_(active_statuses))
                ).all()
            )

        overdue = 0
        due_today = 0
        upcoming_7d = 0
        for row in rows:
            eff_due = _normalize_utc(
                row.snoozed_until if row.status == ReminderStatus.SNOOZED.value and row.snoozed_until else row.due_at
            )
            if eff_due is None:
                continue
            if eff_due < now:
                overdue += 1
            elif eff_due <= utc_end_today:
                due_today += 1
            elif eff_due <= utc_end_7d:
                upcoming_7d += 1

        return {
            "overdue": overdue,
            "due_today": due_today,
            "upcoming_7d": upcoming_7d,
            "total_pending": len(rows),
        }

    def update_with_audit(
        self,
        reminder_id: str,
        *,
        tenant_id: str,
        user_id: str,
        is_manager: bool,
        actor_id: str,
        action: str,
        updates: dict[str, Any],
    ) -> Reminder | None:
        factory = get_session_factory()
        with factory.begin() as session:
            conds = [
                Reminder.id == reminder_id,
                *self._access_conditions(
                    tenant_id=tenant_id, user_id=user_id, is_manager=is_manager
                ),
            ]
            row = session.scalar(select(Reminder).where(*conds))
            if not row:
                return None

            old_snap = reminder_snapshot(row)
            for key, value in updates.items():
                if hasattr(row, key):
                    setattr(row, key, value)
            row.updated_at = datetime.now(timezone.utc)
            session.flush()
            session.add(
                ReminderAudit(
                    id=str(uuid.uuid4()),
                    reminder_id=row.id,
                    actor_id=actor_id,
                    action=action,
                    old_json=old_snap,
                    new_json=reminder_snapshot(row),
                )
            )
            return row

    def claim_due_batch(
        self,
        *,
        batch_size: int = 100,
        now_utc: datetime | None = None,
        worker_token: str | None = None,
    ) -> list[Reminder]:
        """
        Atomically claim due PENDING/SNOOZED reminders across concurrent workers.
        Uses SELECT ... FOR UPDATE SKIP LOCKED on PostgreSQL and atomic CAS on SQLite.
        """
        now = _normalize_utc(now_utc) or datetime.now(timezone.utc)
        token = worker_token or uuid.uuid4().hex
        factory = get_session_factory()

        with factory.begin() as session:
            due_filter = and_(
                Reminder.processing_token.is_(None),
                or_(
                    Reminder.next_retry_at.is_(None),
                    Reminder.next_retry_at <= now,
                ),
                or_(
                    and_(
                        Reminder.status == ReminderStatus.PENDING.value,
                        Reminder.due_at <= now,
                    ),
                    and_(
                        Reminder.status == ReminderStatus.SNOOZED.value,
                        Reminder.snoozed_until <= now,
                    ),
                ),
            )

            dialect_name = session.get_bind().dialect.name
            if dialect_name == "postgresql":
                stmt = (
                    select(Reminder)
                    .where(due_filter)
                    .order_by(Reminder.due_at.asc())
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
                rows = list(session.scalars(stmt).all())
                for r in rows:
                    r.processing_token = token
                session.flush()
                return rows

            # Portable SQLite-safe two-step atomic CAS claim
            candidate_ids = list(
                session.scalars(
                    select(Reminder.id)
                    .where(due_filter)
                    .order_by(Reminder.due_at.asc())
                    .limit(batch_size)
                ).all()
            )
            if not candidate_ids:
                return []

            session.execute(
                update(Reminder)
                .where(Reminder.id.in_(candidate_ids), Reminder.processing_token.is_(None))
                .values(processing_token=token)
            )
            session.flush()
            return list(
                session.scalars(
                    select(Reminder)
                    .where(Reminder.processing_token == token)
                    .order_by(Reminder.due_at.asc())
                ).all()
            )

    def mark_sent(
        self,
        reminder_id: str,
        *,
        actor_id: str = "system_scheduler",
        next_occurrence_fields: dict[str, Any] | None = None,
    ) -> tuple[Reminder | None, Reminder | None]:
        factory = get_session_factory()
        with factory.begin() as session:
            row = session.get(Reminder, reminder_id)
            if not row:
                return None, None
            old_snap = reminder_snapshot(row)
            now = datetime.now(timezone.utc)
            row.status = ReminderStatus.SENT.value
            row.processing_token = None
            row.next_retry_at = None
            row.last_error = None
            row.updated_at = now
            session.flush()
            session.add(
                ReminderAudit(
                    id=str(uuid.uuid4()),
                    reminder_id=row.id,
                    actor_id=actor_id,
                    action="SENT",
                    old_json=old_snap,
                    new_json=reminder_snapshot(row),
                )
            )

            next_row = None
            if next_occurrence_fields:
                next_row = Reminder(
                    id=str(uuid.uuid4()),
                    **next_occurrence_fields,
                )
                session.add(next_row)
                session.flush()
                session.add(
                    ReminderAudit(
                        id=str(uuid.uuid4()),
                        reminder_id=next_row.id,
                        actor_id=actor_id,
                        action="RECURRENCE_CREATED",
                        old_json=None,
                        new_json=reminder_snapshot(next_row),
                    )
                )
            return row, next_row

    def mark_failed_attempt(
        self,
        reminder_id: str,
        *,
        error_msg: str,
        max_retries: int = 3,
        next_retry_at: datetime | None = None,
        actor_id: str = "system_scheduler",
    ) -> Reminder | None:
        factory = get_session_factory()
        with factory.begin() as session:
            row = session.get(Reminder, reminder_id)
            if not row:
                return None
            old_snap = reminder_snapshot(row)
            row.attempts = int(row.attempts or 0) + 1
            row.last_error = error_msg[:1000]
            row.processing_token = None
            row.updated_at = datetime.now(timezone.utc)
            if row.attempts >= max_retries:
                row.status = ReminderStatus.FAILED.value
                row.next_retry_at = None
                action = "FAILED"
            else:
                row.next_retry_at = next_retry_at
                action = "RETRY_SCHEDULED"
            session.flush()
            session.add(
                ReminderAudit(
                    id=str(uuid.uuid4()),
                    reminder_id=row.id,
                    actor_id=actor_id,
                    action=action,
                    old_json=old_snap,
                    new_json=reminder_snapshot(row),
                )
            )
            return row

    def release_processing_token(self, reminder_id: str) -> None:
        factory = get_session_factory()
        with factory.begin() as session:
            session.execute(
                update(Reminder)
                .where(Reminder.id == reminder_id)
                .values(processing_token=None)
            )

    def create_notification(
        self,
        *,
        tenant_id: str,
        user_id: str,
        reminder_id: str,
        title: str,
        body: str,
        related_entity_type: str | None = None,
        related_entity_id: str | None = None,
    ) -> Notification:
        factory = get_session_factory()
        with factory.begin() as session:
            # Idempotency guard: avoid creating duplicate notification for the exact same reminder trigger
            existing = session.scalar(
                select(Notification).where(Notification.reminder_id == reminder_id)
            )
            if existing:
                return existing
            row = Notification(
                id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                user_id=user_id,
                reminder_id=reminder_id,
                title=title[:200],
                body=body,
                related_entity_type=related_entity_type,
                related_entity_id=related_entity_id,
                is_read=False,
            )
            session.add(row)
            session.flush()
            return row

    def list_notifications(
        self,
        *,
        tenant_id: str,
        user_id: str,
        unread_only: bool = False,
        limit: int = 20,
    ) -> tuple[list[Notification], int, int]:
        factory = get_session_factory()
        with factory() as session:
            base = [Notification.tenant_id == tenant_id, Notification.user_id == user_id]
            unread_count = (
                session.scalar(
                    select(func.count())
                    .select_from(Notification)
                    .where(*base, Notification.is_read.is_(False))
                )
                or 0
            )
            total_count = (
                session.scalar(select(func.count()).select_from(Notification).where(*base)) or 0
            )
            q_conds = [*base]
            if unread_only:
                q_conds.append(Notification.is_read.is_(False))
            items = list(
                session.scalars(
                    select(Notification)
                    .where(*q_conds)
                    .order_by(Notification.created_at.desc())
                    .limit(limit)
                ).all()
            )
            return items, int(unread_count), int(total_count)

    def mark_notification_read(
        self, notification_id: str, *, tenant_id: str, user_id: str
    ) -> Notification | None:
        factory = get_session_factory()
        with factory.begin() as session:
            row = session.scalar(
                select(Notification).where(
                    Notification.id == notification_id,
                    Notification.tenant_id == tenant_id,
                    Notification.user_id == user_id,
                )
            )
            if not row:
                return None
            row.is_read = True
            session.flush()
            return row

    def mark_all_notifications_read(self, *, tenant_id: str, user_id: str) -> int:
        factory = get_session_factory()
        with factory.begin() as session:
            res = session.execute(
                update(Notification)
                .where(
                    Notification.tenant_id == tenant_id,
                    Notification.user_id == user_id,
                    Notification.is_read.is_(False),
                )
                .values(is_read=True)
            )
            return int(res.rowcount or 0)
