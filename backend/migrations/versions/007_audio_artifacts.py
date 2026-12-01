"""Audio artifact input keys and versioned metadata."""

import sqlalchemy as sa
from alembic import op

revision = "007_audio_artifacts"
down_revision = "006_source_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("artifacts", sa.Column("cache_key", sa.Text(), nullable=True))
    op.add_column("artifacts", sa.Column("metadata_json", sa.Text(), nullable=True))
    op.create_index("ix_artifacts_cache_key", "artifacts", ["cache_key"])


def downgrade() -> None:
    raise RuntimeError("Forward-only migrations; restore a backup to roll back")
