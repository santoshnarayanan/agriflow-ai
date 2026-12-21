"""Farm: the top of the hierarchy (Farm -> Field -> Crop)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Farm(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str = Field(min_length=1, max_length=200)
    region: str | None = Field(default=None, max_length=200)
    # Optional. Needed for a live weather forecast for the farm (decimal degrees).
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
