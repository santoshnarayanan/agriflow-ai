"""Request bodies for the API. Responses use the domain models directly.

Pydantic validates every field here, so bad input gets a 422 before any service runs.
"""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class FarmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    region: str | None = Field(default=None, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90, description="Decimal degrees")
    longitude: float | None = Field(default=None, ge=-180, le=180, description="Decimal degrees")


class FieldIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    area_ha: float = Field(gt=0, description="Area in hectares")
    soil_type: str | None = Field(default=None, max_length=100)


class CropIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    variety: str | None = Field(default=None, max_length=100)
    sown_on: date | None = None
    harvested_on: date | None = None
