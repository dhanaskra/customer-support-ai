
"""Change knowledge embedding dimension to 768."""

from alembic import op
from pgvector.sqlalchemy import Vector


# Revision identifiers
revision = "44fed20f109a"
down_revision = "fd797a2026dd"  # Replace with your previous migration revision ID
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Remove old mock vectors before changing dimensions.
    op.execute(
        "UPDATE knowledge_chunks SET embedding = NULL"
    )

    op.alter_column(
        "knowledge_chunks",
        "embedding",
        existing_type=Vector(1536),
        type_=Vector(768),
        existing_nullable=True,
        postgresql_using="NULL::vector(768)",
    )


def downgrade() -> None:
    op.alter_column(
        "knowledge_chunks",
        "embedding",
        existing_type=Vector(768),
        type_=Vector(1536),
        existing_nullable=True,
        postgresql_using="NULL::vector(1536)",
    )
