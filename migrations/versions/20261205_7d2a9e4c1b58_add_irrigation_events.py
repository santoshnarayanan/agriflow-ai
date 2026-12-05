"""add irrigation events as a TimescaleDB hypertable

Revision ID: 7d2a9e4c1b58
Revises: 5b9d0c2a7f41
Create Date: 2026-12-05 22:00:00.000000

Phase 10. Same pattern as the soil and weather tables: 7-day chunks, compression after 7 days,
retention of 2 years.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7d2a9e4c1b58"
down_revision: str | None = "5b9d0c2a7f41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "irrigation_events",
        sa.Column("field_id", sa.UUID(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("applied_mm", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["field_id"], ["fields.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("field_id", "observed_at"),
    )
    op.execute(
        "SELECT create_hypertable('irrigation_events', 'observed_at', "
        "chunk_time_interval => INTERVAL '7 days')"
    )
    op.execute(
        "ALTER TABLE irrigation_events SET (timescaledb.compress, "
        "timescaledb.compress_segmentby = 'field_id')"
    )
    op.execute("SELECT add_compression_policy('irrigation_events', INTERVAL '7 days')")
    op.execute("SELECT add_retention_policy('irrigation_events', INTERVAL '2 years')")


def downgrade() -> None:
    op.drop_table("irrigation_events")
