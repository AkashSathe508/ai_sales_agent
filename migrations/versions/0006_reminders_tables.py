"""Alembic migration for reminders, notifications, and reminder_audit tables."""
from alembic import op

from app.database.base import Base
from app.reminders.models import Notification, Reminder, ReminderAudit

revision = "0006_reminders"
down_revision = "0005_presentations"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(
        bind=bind,
        tables=[Reminder.__table__, Notification.__table__, ReminderAudit.__table__],
    )


def downgrade():
    bind = op.get_bind()
    Base.metadata.drop_all(
        bind=bind,
        tables=[ReminderAudit.__table__, Notification.__table__, Reminder.__table__],
    )
