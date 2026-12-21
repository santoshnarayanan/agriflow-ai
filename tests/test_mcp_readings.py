"""MCP readings tools (Phase 11): soil moisture and irrigation summaries for one field.

Readings are seeded relative to now, so they fall inside the summary window. No Claude calls."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from agriflow.domain.timeseries import IrrigationEvent, SoilMoistureReading
from agriflow.forecasting.simulate import DEFAULT_DEPTH_CM
from agriflow.mcp_server import tools
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.repositories.reading_repository import ReadingRepository
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService


def _field(session: Session):
    farm = FarmService(FarmRepository(session)).create("Green Valley", "Punjab")
    return FieldService(FarmRepository(session), FieldRepository(session)).create(
        farm.id, "Plot A", 7.5, "loam"
    )


def _seed(session: Session, field_id, moisture: list[float], irrigations: list[float]) -> None:
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    repo = ReadingRepository(session)
    repo.add_soil(
        [
            SoilMoistureReading(
                field_id=field_id,
                observed_at=now - timedelta(hours=len(moisture) - i),
                depth_cm=DEFAULT_DEPTH_CM,
                moisture_pct=value,
                source="simulated",
            )
            for i, value in enumerate(moisture)
        ]
    )
    repo.add_irrigation(
        [
            IrrigationEvent(
                field_id=field_id,
                observed_at=now - timedelta(days=len(irrigations) - i),
                applied_mm=mm,
                source="simulated",
            )
            for i, mm in enumerate(irrigations)
        ]
    )


def test_soil_moisture_summary_reports_latest_and_range(session: Session):
    field = _field(session)
    _seed(session, field.id, moisture=[22.0, 18.5, 15.0], irrigations=[])

    result = tools.soil_moisture_summary(session, field.id, days=2)

    assert result["count"] == 3
    assert result["latest"]["moisture_pct"] == 15.0
    assert result["min_pct"] == 15.0
    assert result["max_pct"] == 22.0


def test_soil_moisture_summary_with_no_readings_says_so(session: Session):
    field = _field(session)
    result = tools.soil_moisture_summary(session, field.id)
    assert result["count"] == 0
    assert "No soil moisture readings" in result["note"]


def test_irrigation_summary_totals_the_water(session: Session):
    field = _field(session)
    _seed(session, field.id, moisture=[], irrigations=[10.0, 25.0])

    result = tools.irrigation_summary(session, field.id, days=7)

    assert result["count"] == 2
    assert result["total_applied_mm"] == 35.0


def test_unknown_field_is_a_clear_message(session: Session):
    with pytest.raises(ValueError):
        tools.soil_moisture_summary(session, field_id=_unknown_id())


def test_days_outside_range_is_refused(session: Session):
    field = _field(session)
    with pytest.raises(ValueError, match="days must be between"):
        tools.irrigation_summary(session, field.id, days=90)


def _unknown_id():
    from uuid import uuid4

    return uuid4()
