"""Add users.must_change_password and ensure audit_logs table exists."""
from alembic import op
import sqlalchemy as sa

from app.database.base import Base
from app.database.models.orm_models import AuditLog

revision = "0007_team_must_change_password"
down_revision = "0006_reminders"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "users" in inspector.get_table_names():
        cols = {col["name"] for col in inspector.get_columns("users")}
        if "must_change_password" not in cols:
            op.add_column(
                "users",
                sa.Column(
                    "must_change_password",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.false(),
                ),
            )
    Base.metadata.create_all(bind=bind, tables=[AuditLog.__table__])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "users" in inspector.get_table_names():
        cols = {col["name"] for col in inspector.get_columns("users")}
        if "must_change_password" in cols:
            op.drop_column("users", "must_change_password")
