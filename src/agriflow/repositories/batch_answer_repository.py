"""Batch answer repository: the only code that reads or writes the batch_answers table.

Phase 9.5. Each row is one field in one batch, written as pending at submit time and finished
when the batch's results are collected.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from agriflow.db.models import BatchAnswerRow


class BatchAnswerRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_all(self, rows: list[BatchAnswerRow]) -> None:
        self._session.add_all(rows)
        self._session.commit()

    def pending(self, batch_id: str) -> list[BatchAnswerRow]:
        stmt = select(BatchAnswerRow).where(
            BatchAnswerRow.batch_id == batch_id, BatchAnswerRow.status == "pending"
        )
        return list(self._session.scalars(stmt))

    def latest_batch_id(self) -> str | None:
        stmt = select(BatchAnswerRow.batch_id).order_by(BatchAnswerRow.submitted_at.desc()).limit(1)
        return self._session.scalars(stmt).first()

    def pending_for_field(self, batch_id: str, field_id: UUID) -> BatchAnswerRow | None:
        stmt = select(BatchAnswerRow).where(
            BatchAnswerRow.batch_id == batch_id,
            BatchAnswerRow.field_id == field_id,
            BatchAnswerRow.status == "pending",
        )
        return self._session.scalars(stmt).first()

    def latest_saved(self, field_id: UUID) -> BatchAnswerRow | None:
        stmt = (
            select(BatchAnswerRow)
            .where(BatchAnswerRow.field_id == field_id, BatchAnswerRow.status == "saved")
            .order_by(BatchAnswerRow.saved_at.desc())
            .limit(1)
        )
        return self._session.scalars(stmt).first()

    def save(self) -> None:
        self._session.commit()
