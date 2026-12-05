"""add soil moisture and weather readings as TimescaleDB hypertables

Revision ID: 3e8b1d6f0a24
Revises: 797b23dc4862
Create Date: 2026-12-05 12:00:00.000000

Phase 10. Needs the TimescaleDB extension in the database (see compose.yaml).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3e8b1d6f0a24"
down_revision: str | None = "797b23dc4862"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")

    op.create_table(
        "soil_moisture_readings",
        sa.Column("field_id", sa.UUID(), nullable=False),
        sa.Column("depth_cm", sa.Integer(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("moisture_pct", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["field_id"], ["fields.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("field_id", "depth_cm", "observed_at"),
    )
    # One chunk per week of readings. Compress chunks older than a week, keep two years.
    op.execute(
        "SELECT create_hypertable('soil_moisture_readings', 'observed_at', "
        "chunk_time_interval => INTERVAL '7 days')"
    )
    op.execute(
        "ALTER TABLE soil_moisture_readings SET (timescaledb.compress, "
        "timescaledb.compress_segmentby = 'field_id, depth_cm')"
    )
    op.execute("SELECT add_compression_policy('soil_moisture_readings', INTERVAL '7 days')")
    op.execute("SELECT add_retention_policy('soil_moisture_readings', INTERVAL '2 years')")

    op.create_table(
        "weather_readings",
        sa.Column("farm_id", sa.UUID(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temp_c", sa.Float(), nullable=False),
        sa.Column("rain_mm", sa.Float(), nullable=False),
        sa.Column("humidity_pct", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["farm_id"], ["farms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("farm_id", "observed_at"),
    )
    op.execute(
        "SELECT create_hypertable('weather_readings', 'observed_at', "
        "chunk_time_interval => INTERVAL '7 days')"
    )
    op.execute(
        "ALTER TABLE weather_readings SET (timescaledb.compress, "
        "timescaledb.compress_segmentby = 'farm_id')"
    )
    op.execute("SELECT add_compression_policy('weather_readings', INTERVAL '7 days')")
    op.execute("SELECT add_retention_policy('weather_readings', INTERVAL '2 years')")


def downgrade() -> None:
    # Dropping a hypertable also removes its compression and retention jobs.
    op.drop_table("weather_readings")
    op.drop_table("soil_moisture_readings")
