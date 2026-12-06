"""add the daily soil moisture continuous aggregate

Revision ID: 5b9d0c2a7f41
Revises: c4a7e2f19b30
Create Date: 2026-12-05 21:00:00.000000

Phase 10. The SQL is shared with the database tests (agriflow.db.aggregates).
"""

from collections.abc import Sequence

from alembic import op

from agriflow.db.aggregates import (
    ADD_SOIL_MOISTURE_DAILY_POLICY_SQL,
    CREATE_SOIL_MOISTURE_DAILY_SQL,
    DROP_SOIL_MOISTURE_DAILY_SQL,
)

revision: str = "5b9d0c2a7f41"
down_revision: str | None = "c4a7e2f19b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(CREATE_SOIL_MOISTURE_DAILY_SQL)
    op.execute(ADD_SOIL_MOISTURE_DAILY_POLICY_SQL)


def downgrade() -> None:
    op.execute(DROP_SOIL_MOISTURE_DAILY_SQL)
