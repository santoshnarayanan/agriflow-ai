"""Sensor and weather readings. All timestamps are timezone-aware (stored as UTC).

Soil moisture is volumetric water content in percent, at one depth below the surface.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, field_validator
from pydantic import Field as PydanticField


def _require_timezone(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("observed_at must include a timezone")
    return value


class SoilMoistureReading(BaseModel):
    field_id: UUID
    observed_at: datetime
    depth_cm: int = PydanticField(gt=0, le=200, description="Depth below the surface, in cm")
    moisture_pct: float = PydanticField(ge=0, le=100, description="Volumetric water content, %")
    source: str = PydanticField(min_length=1, max_length=50, description="Sensor id or 'simulated'")

    _check_time = field_validator("observed_at")(_require_timezone)


class SoilTemperatureReading(BaseModel):
    field_id: UUID
    observed_at: datetime
    depth_cm: int = PydanticField(gt=0, le=200, description="Depth below the surface, in cm")
    temperature_c: float = PydanticField(ge=-20, le=60, description="Soil temperature, degrees Celsius")
    source: str = PydanticField(min_length=1, max_length=50, description="Sensor id or 'simulated'")

    _check_time = field_validator("observed_at")(_require_timezone)


class WeatherReading(BaseModel):
    farm_id: UUID
    observed_at: datetime
    temp_c: float = PydanticField(ge=-60, le=60)
    rain_mm: float = PydanticField(ge=0, le=500, description="Rain in the hour, in mm")
    humidity_pct: float = PydanticField(ge=0, le=100)
    source: str = PydanticField(min_length=1, max_length=50)

    _check_time = field_validator("observed_at")(_require_timezone)


class IrrigationEvent(BaseModel):
    """One watering of a field. Irrigation is an event, not a regular reading."""

    field_id: UUID
    observed_at: datetime
    applied_mm: float = PydanticField(ge=0, le=200, description="Water applied, in mm of depth")
    source: str = PydanticField(min_length=1, max_length=50, description="Controller id or 'simulated'")

    _check_time = field_validator("observed_at")(_require_timezone)
