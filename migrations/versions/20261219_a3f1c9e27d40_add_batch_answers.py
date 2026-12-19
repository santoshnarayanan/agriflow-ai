"""add batch answers: one row per field per nightly batch, with its result and cost

Revision ID: a3f1c9e27d40
Revises: 7d2a9e4c1b58
Create Date: 2026-12-19 09:00:00.000000

Phase 9.5. Replaces the per-field JSON files: the database is now the only copy of a batch answer.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a3f1c9e27d40"
down_revision: str | None = "7d2a9e4c1b58"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "batch_answers",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("field_id", sa.UUID(), nullable=False),
        sa.Column("batch_id", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("field_context", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("urgency", sa.String(length=10), nullable=True),
        sa.Column("confidence", sa.String(length=10), nullable=True),
        sa.Column("actions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("data_gaps", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("cache_read_tokens", sa.Integer(), nullable=False),
        sa.Column("cache_write_tokens", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["field_id"], ["fields.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("field_id", "batch_id", name="uq_batch_answers_field_batch"),
    )
    op.create_index(op.f("ix_batch_answers_field_id"), "batch_answers", ["field_id"])
    op.create_index(op.f("ix_batch_answers_batch_id"), "batch_answers", ["batch_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_batch_answers_batch_id"), table_name="batch_answers")
    op.drop_index(op.f("ix_batch_answers_field_id"), table_name="batch_answers")
    op.drop_table("batch_answers")
