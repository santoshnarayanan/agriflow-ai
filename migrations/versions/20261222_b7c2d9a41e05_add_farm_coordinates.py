"""add farm coordinates: optional latitude and longitude for a live weather forecast

Revision ID: b7c2d9a41e05
Revises: a3f1c9e27d40
Create Date: 2026-12-22 09:00:00.000000

Phase 11. Both columns are nullable, so existing farms keep working without coordinates.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7c2d9a41e05"
down_revision: str | None = "a3f1c9e27d40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("farms", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("farms", sa.Column("longitude", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("farms", "longitude")
    op.drop_column("farms", "latitude")
