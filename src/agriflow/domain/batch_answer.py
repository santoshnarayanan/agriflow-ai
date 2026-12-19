"""A stored nightly-batch answer for one field. Pure model: no database or Claude calls."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

Level = Literal["low", "medium", "high"]


class BatchAnswerView(BaseModel):
    """The newest saved batch answer for a field, and whether the field changed since."""

    field_id: UUID
    batch_id: str
    saved_at: datetime
    model: str
    summary: str
    urgency: Level
    confidence: Level
    actions: list[str]
    data_gaps: list[str]
    cost_usd: float | None
    stale: bool  # True when the field's details differ from what the batch was sent
