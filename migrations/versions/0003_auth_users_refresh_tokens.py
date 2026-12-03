"""Add organizations, users auth columns, and refresh_tokens tables."""
from alembic import op
from sqlalchemy import Column, DateTime, Integer, String, inspect

from app.database.base import Base
from app.database.models.orm_models import (
    Customer,
    Deal,
    Interaction,
    Lead,
    Organization,
    RefreshToken,
    User,
)

revision = "0003_auth_users"
down_revision = "0002_api_persistence"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    Base.metadata.create_all(
        bind=bind,
        tables=[
            Organization.__table__,
            User.__table__,
            RefreshToken.__table__,
            Lead.__table__,
            Customer.__table__,
            Deal.__table__,
            Interaction.__table__,
        ],
    )
    if inspector.has_table("users"):
        existing = {c["name"] for c in inspector.get_columns("users")}
        additions = [
            Column("password_hash", String(256), nullable=True),
            Column("failed_login_attempts", Integer, nullable=False, server_default="0"),
            Column("locked_until", DateTime(timezone=True), nullable=True),
            Column("last_login_at", DateTime(timezone=True), nullable=True),
        ]
        for col in additions:
            if col.name not in existing:
                op.add_column("users", col)


def downgrade():
    bind = op.get_bind()
    Base.metadata.drop_all(
        bind=bind,
        tables=[RefreshToken.__table__, User.__table__, Organization.__table__],
    )
