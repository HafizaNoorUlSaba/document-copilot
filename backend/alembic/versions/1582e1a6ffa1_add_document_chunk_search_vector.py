"""add document chunk search vector

Revision ID: 1582e1a6ffa1
Revises: e984cb3d3582
Create Date: 2026-12-11 21:45:06.792790

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '1582e1a6ffa1'
down_revision: Union[str, Sequence[str], None] = 'e984cb3d3582'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "document_chunks",
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed(
                "to_tsvector('english'::regconfig, COALESCE(text, ''::text))",
                persisted=True,
            ),
            nullable=True,
        ),
    )

    op.create_index(
        "ix_document_chunks_search_vector",
        "document_chunks",
        ["search_vector"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_chunks_search_vector",
        table_name="document_chunks",
    )

    op.drop_column("document_chunks", "search_vector")