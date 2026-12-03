"""Add knowledge_folders, knowledge_documents, and knowledge_chunks tables."""
from alembic import op

from app.database.base import Base
from app.database.models.orm_models import KnowledgeChunk, KnowledgeDocument, KnowledgeFolder

revision = "0004_knowledge_base"
down_revision = "0003_auth_users"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(
        bind=bind,
        tables=[
            KnowledgeFolder.__table__,
            KnowledgeDocument.__table__,
            KnowledgeChunk.__table__,
        ],
    )


def downgrade():
    bind = op.get_bind()
    Base.metadata.drop_all(
        bind=bind,
        tables=[
            KnowledgeChunk.__table__,
            KnowledgeDocument.__table__,
            KnowledgeFolder.__table__,
        ],
    )
