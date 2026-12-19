"""Batch answer service: records a batch as it is submitted and collected, and serves the latest
saved answer for a field.

CCA topics: the stored answer records the exact input sent, so a later check can tell whether
the answer still matches the field. Cost is stored per request, so it can be checked against the
Console bill.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from agriflow.agents.schemas import FieldRecommendation
from agriflow.db.models import BatchAnswerRow
from agriflow.domain.batch_answer import BatchAnswerView
from agriflow.repositories.batch_answer_repository import BatchAnswerRepository
from agriflow.services.recommendation_service import RecommendationService


class BatchAnswerService:
    def __init__(self, answers: BatchAnswerRepository, recommendations: RecommendationService) -> None:
        self._answers = answers
        self._recommendations = recommendations

    def record_submission(
        self, batch_id: str, submitted_at: datetime, model: str, contexts: dict[UUID, str]
    ) -> None:
        """One pending row per field, holding the exact text sent to Claude."""
        self._answers.add_all(
            [
                BatchAnswerRow(
                    field_id=field_id,
                    batch_id=batch_id,
                    status="pending",
                    submitted_at=submitted_at,
                    model=model,
                    field_context=context,
                )
                for field_id, context in contexts.items()
            ]
        )

    def latest_batch_id(self) -> str | None:
        """The newest batch that was recorded at submit time, or None if none has been."""
        return self._answers.latest_batch_id()

    def has_pending(self, batch_id: str) -> bool:
        return bool(self._answers.pending(batch_id))

    def record_result(
        self,
        batch_id: str,
        field_id: UUID,
        *,
        recommendation: FieldRecommendation | None,
        error: str | None,
        usage: dict[str, Any] | None,
        saved_at: datetime,
    ) -> bool:
        """Finish one pending row. Returns False if there was no pending row to finish."""
        row = self._answers.pending_for_field(batch_id, field_id)
        if row is None:
            return False
        if usage:
            row.input_tokens = usage["input_tokens"]
            row.output_tokens = usage["output_tokens"]
            row.cache_read_tokens = usage["cache_read_tokens"]
            row.cache_write_tokens = usage["cache_write_tokens"]
            row.cost_usd = usage["cost_usd"]
        if recommendation is not None:
            row.status = "saved"
            row.saved_at = saved_at
            row.summary = recommendation.summary
            row.urgency = recommendation.urgency
            row.confidence = recommendation.confidence
            row.actions = recommendation.actions
            row.data_gaps = recommendation.data_gaps
        else:
            row.status = "failed"
            row.error = error
        self._answers.save()
        return True

    def latest_for_field(self, field_id: UUID) -> BatchAnswerView | None:
        row = self._answers.latest_saved(field_id)
        if row is None:
            return None
        current = self._recommendations.field_context(field_id)
        return BatchAnswerView(
            field_id=row.field_id,
            batch_id=row.batch_id,
            saved_at=row.saved_at,
            model=row.model,
            summary=row.summary,
            urgency=row.urgency,
            confidence=row.confidence,
            actions=row.actions or [],
            data_gaps=row.data_gaps or [],
            cost_usd=row.cost_usd,
            stale=current != row.field_context,
        )
