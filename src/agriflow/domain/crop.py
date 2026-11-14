"""Crop: what is grown in a Field during a season. Dates must be in order."""

from datetime import date
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, model_validator


class Crop(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    field_id: UUID
    name: str = Field(min_length=1, max_length=100)
    variety: str | None = Field(default=None, max_length=100)
    sown_on: date | None = None
    harvested_on: date | None = None

    @model_validator(mode="after")
    def harvest_after_sowing(self) -> "Crop":
        if self.sown_on and self.harvested_on and self.harvested_on < self.sown_on:
            raise ValueError("harvested_on cannot be before sown_on")
        return self
