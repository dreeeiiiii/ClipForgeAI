import sqlalchemy as sa
from alembic import op

revision = "003_system_snapshots"
down_revision = "002_job_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_snapshots",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("recommended_profile", sa.String, nullable=False),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.Column("captured_at", sa.Float, nullable=False),
    )


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only during the MVP")
