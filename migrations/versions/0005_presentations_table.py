"""Add presentations table for versioned PPTX metadata."""
from alembic import op

from app.database.base import Base
from app.database.models.orm_models import PresentationRecord

revision = "0005_presentations"
down_revision = "0004_knowledge_base"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, tables=[PresentationRecord.__table__])


def downgrade():
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, tables=[PresentationRecord.__table__])
