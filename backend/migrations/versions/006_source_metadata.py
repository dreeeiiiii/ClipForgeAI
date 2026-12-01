"""Persist validated ffprobe facts and associate a queued inspection with a source."""

import sqlalchemy as sa
from alembic import op

revision = "006_source_metadata"
down_revision = "005_source_import_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for name, column_type in [
        ("duration_ms", sa.Integer()),
        ("width", sa.Integer()),
        ("height", sa.Integer()),
        ("video_codec", sa.String()),
        ("fps", sa.Float()),
        ("media_metadata", sa.JSON()),
    ]:
        op.add_column("sources", sa.Column(name, column_type, nullable=True))
    op.execute(
        "ALTER TABLE sources ADD COLUMN inspection_job_id VARCHAR REFERENCES jobs(id)"
    )
    op.create_index(
        "ix_sources_inspection_job", "sources", ["inspection_job_id"], unique=True
    )


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only during the MVP")
