"""Durable receipts for streamed uploads; media inspection arrives separately."""

import sqlalchemy as sa
from alembic import op

revision = "004_uploaded_sources"
down_revision = "003_system_snapshots"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column(
            "project_id", sa.String, sa.ForeignKey("projects.id"), nullable=False
        ),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("original_ref", sa.String, nullable=False),
        sa.Column("path", sa.String, nullable=False, unique=True),
        sa.Column("sha256", sa.String, nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("media_type", sa.String, nullable=False),
        sa.Column("ingest_status", sa.String, nullable=False),
        sa.Column("created_at", sa.Float, nullable=False),
    )
    op.create_index("ix_sources_project", "sources", ["project_id"])


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only during the MVP")
