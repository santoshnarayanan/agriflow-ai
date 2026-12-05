"""add soil temperature readings as a TimescaleDB hypertable

Revision ID: c4a7e2f19b30
Revises: 3e8b1d6f0a24
Create Date: 2026-12-05 21:00:00.000000

Phase 10. Same pattern as the soil moisture table: weekly chunks, compression after 7 days,
retention of 2 years.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4a7e2f19b30"
down_revision: str | None = "3e8b1d6f0a24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "soil_temperature_readings",
        sa.Column("field_id", sa.UUID(), nullable=False),
        sa.Column("depth_cm", sa.Integer(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["field_id"], ["fields.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("field_id", "depth_cm", "observed_at"),
    )
    op.execute(
        "SELECT create_hypertable('soil_temperature_readings', 'observed_at', "
        "chunk_time_interval => INTERVAL '7 days')"
    )
    op.execute(
        "ALTER TABLE soil_temperature_readings SET (timescaledb.compress, "
        "timescaledb.compress_segmentby = 'field_id, depth_cm')"
    )
    op.execute("SELECT add_compression_policy('soil_temperature_readings', INTERVAL '7 days')")
    op.execute("SELECT add_retention_policy('soil_temperature_readings', INTERVAL '2 years')")


def downgrade() -> None:
    op.drop_table("soil_temperature_readings")
