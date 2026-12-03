"""Create durable API run, proposal, approval, and activity records."""
from alembic import op
from sqlalchemy import Column, JSON, String, Text, inspect
from app.database.models.orm_models import (
    ActivityEvent, AgentRun, ApprovalHistory, ProposalRecord, ToolCallRecord,
)

revision = "0002_api_persistence"
down_revision = "0001_rag_pgvector"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    from app.database.base import Base
    additions = {
        "agent_runs": [
            Column("correlation_id", String(64), nullable=True),
            Column("result", JSON, nullable=True),
        ],
        "proposals": [
            Column("run_id", String(64), nullable=True),
            Column("presentation_path", Text, nullable=True),
        ],
        "tool_calls": [
            Column("organization_id", String(64), nullable=True),
            Column("correlation_id", String(64), nullable=True),
            Column("agent", String(128), nullable=True),
            Column("entity_id", String(128), nullable=True),
        ],
    }
    inspector = inspect(bind)
    for table_name, columns in additions.items():
        if inspector.has_table(table_name):
            existing = {column["name"] for column in inspector.get_columns(table_name)}
            for column in columns:
                if column.name not in existing:
                    op.add_column(table_name, column)
    Base.metadata.create_all(bind=bind, tables=[
        AgentRun.__table__, ProposalRecord.__table__, ApprovalHistory.__table__,
        ActivityEvent.__table__, ToolCallRecord.__table__,
    ])
    for table in (AgentRun.__table__, ProposalRecord.__table__, ToolCallRecord.__table__):
        for index in table.indexes:
            index.create(bind=bind, checkfirst=True)


def downgrade():
    bind = op.get_bind()
    from app.database.base import Base
    Base.metadata.drop_all(bind=bind, tables=[
        ActivityEvent.__table__, ApprovalHistory.__table__, ToolCallRecord.__table__,
        ProposalRecord.__table__, AgentRun.__table__,
    ])
