"""Persist acknowledged import requests and associate one source with each job."""

import sqlalchemy as sa
from alembic import op

revision = "005_source_import_jobs"
down_revision = "004_uploaded_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "jobs", sa.Column("input_json", sa.JSON, nullable=False, server_default="{}")
    )
    op.execute("ALTER TABLE sources ADD COLUMN job_id VARCHAR REFERENCES jobs(id)")
    op.create_index("ix_sources_job", "sources", ["job_id"], unique=True)


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only during the MVP")
