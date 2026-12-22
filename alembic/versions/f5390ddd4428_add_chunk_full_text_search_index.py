"""add chunk full text search index

Revision ID: f5390ddd4428
Revises: 3c94f42a8b49
Create Date: 2026-12-22 08:15:48.213168

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f5390ddd4428'
down_revision: Union[str, Sequence[str], None] = '3c94f42a8b49'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


from alembic import op


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX ix_document_chunks_content_fts
        ON document_chunks
        USING GIN (
            to_tsvector('english'::regconfig, content)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_content_fts")
