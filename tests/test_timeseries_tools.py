"""Soil and weather tools and the reading service, with fake stores. No database, no network.

CCA topics: read-only tools with strict input validation, and results that say where the data came from.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from agriflow.agents.tools import TOOL_DEFINITIONS, ToolExecutor
from agriflow.domain.timeseries import SoilMoistureReading
from agriflow.forecasting.simulate import simulate_soil_moisture, simulate_weather
from agriflow.services.errors import NotFoundError
from agriflow.services.reading_service import MAX_DAYS, ReadingService

NOW = datetime(2026, 12, 5, 12, tzinfo=UTC)
FIELD = UUID(int=10)
FARM = UUID(int=20)


class FakeFields:
    def get(self, field_id):
        if field_id != FIELD:
            raise NotFoundError(f"Field {field_id} not found")
        return object()


class FakeFarms:
    def get(self, farm_id):
        if farm_id != FARM:
            raise NotFoundError(f"Farm {farm_id} not found")
        return object()


class FakeReadings:
    def __init__(self, soil, weather):
        self.soil = soil
        self.weather = weather

    def soil_since(self, field_id, since, depth_cm):
        return [r for r in self.soil if r.field_id == field_id and r.observed_at >= since and r.depth_cm == depth_cm]

    def weather_since(self, farm_id, since):
        return [r for r in self.weather if r.farm_id == farm_id and r.observed_at >= since]

    def soil_temperature_since(self, field_id, since, depth_cm):
        return []

    def irrigation_since(self, field_id, since):
        return []


def _service(soil=None, weather=None) -> ReadingService:
    start = NOW - timedelta(days=10)
    soil = soil if soil is not None else simulate_soil_moisture(FIELD, start, 24 * 10, seed=3)
    weather = weather if weather is not None else simulate_weather(FARM, start, 24 * 10, seed=3)
    return ReadingService(FakeFields(), FakeFarms(), FakeReadings(soil, weather), clock=lambda: NOW)


def _executor(service: ReadingService | None) -> ToolExecutor:
    return ToolExecutor(None, None, None, None, service)


def test_reading_tools_are_offered_only_when_a_reading_service_exists():
    names = {d["name"] for d in _executor(_service()).definitions()}
    assert {"get_soil_moisture", "get_weather"} <= names
    names_without = {d["name"] for d in _executor(None).definitions()}
    assert "get_soil_moisture" not in names_without and "get_weather" not in names_without


def test_tool_schemas_are_strict_and_list_every_property():
    for definition in TOOL_DEFINITIONS:
        if definition["name"] in {"get_soil_moisture", "get_weather"}:
            schema = definition["input_schema"]
            assert schema["additionalProperties"] is False
            assert set(schema["required"]) == set(schema["properties"])


def test_soil_moisture_tool_returns_summary_with_source():
    output, is_error = _executor(_service()).run(
        "get_soil_moisture", {"field_id": str(FIELD), "days": 7}
    )
    assert is_error is False
    assert '"sources": ["simulated"]' in output
    assert '"depth_cm": 30' in output
    assert '"latest"' in output


def test_soil_moisture_summary_numbers_are_consistent():
    summary = _service().soil_moisture_summary(FIELD, days=7)
    # 10 days of hourly data; the last 7 days hold 168 readings (the series ends one hour before now).
    assert summary["count"] == 168
    assert summary["min_pct"] <= summary["mean_pct"] <= summary["max_pct"]
    assert len(summary["daily_mean_pct"]) <= 8


def test_weather_summary_sums_rain_per_day():
    summary = _service().weather_summary(FARM, days=7)
    total = sum(d["value"] for d in summary["daily_rain_mm"])
    assert total == pytest.approx(summary["total_rain_mm"], abs=0.5)


def test_no_readings_is_an_answer_not_an_error():
    output, is_error = _executor(_service(soil=[])).run(
        "get_soil_moisture", {"field_id": str(FIELD), "days": 7}
    )
    assert is_error is False
    assert "No soil moisture readings" in output


@pytest.mark.parametrize("days", [0, MAX_DAYS + 1])
def test_days_outside_range_are_rejected(days):
    _, is_error = _executor(_service()).run(
        "get_soil_moisture", {"field_id": str(FIELD), "days": days}
    )
    assert is_error is True


def test_unknown_field_is_an_error_result():
    output, is_error = _executor(_service()).run(
        "get_soil_moisture", {"field_id": str(UUID(int=999)), "days": 7}
    )
    assert is_error is True
    assert "not found" in output


def test_extra_input_fields_are_refused():
    _, is_error = _executor(_service()).run(
        "get_weather", {"farm_id": str(FARM), "days": 7, "farm_name": "x"}
    )
    assert is_error is True


def test_readings_must_carry_a_timezone():
    with pytest.raises(ValidationError):
        SoilMoistureReading(
            field_id=FIELD,
            observed_at=datetime(2026, 12, 5, 12),
            depth_cm=30,
            moisture_pct=30.0,
            source="simulated",
        )


def _long_service(days: int = 60) -> ReadingService:
    start = NOW - timedelta(days=days)
    soil = simulate_soil_moisture(FIELD, start, 24 * days, seed=5)
    weather = simulate_weather(FARM, start, 24 * days, seed=5)
    return ReadingService(FakeFields(), FakeFarms(), FakeReadings(soil, weather), clock=lambda: NOW)


def test_forecast_tool_returns_hourly_forecast_and_reliability_check():
    import json

    output, is_error = _executor(_long_service()).run(
        "get_soil_moisture_forecast", {"field_id": str(FIELD), "hours": 12}
    )
    assert is_error is False
    data = json.loads(output)
    assert len(data["forecast"]) == 12
    assert data["sources"] == ["simulated"]
    check = data["reliability_check_7_days"]
    assert {"naive_mae_pct", "model_mae_pct", "model_beats_naive"} <= set(check)


def test_forecast_tool_offered_only_with_reading_service():
    assert "get_soil_moisture_forecast" in {d["name"] for d in _executor(_service()).definitions()}
    assert "get_soil_moisture_forecast" not in {d["name"] for d in _executor(None).definitions()}


def test_forecast_without_history_is_a_note_not_an_error():
    output, is_error = _executor(_long_service()).run(
        "get_soil_moisture_forecast", {"field_id": str(FIELD), "hours": 6}
    )
    assert is_error is False
    empty = _service(soil=[])
    output, is_error = _executor(empty).run(
        "get_soil_moisture_forecast", {"field_id": str(FIELD), "hours": 6}
    )
    assert is_error is False
    assert "No soil moisture readings to forecast from" in output


def test_forecast_with_short_history_says_so():
    output, is_error = _executor(_service()).run(
        "get_soil_moisture_forecast", {"field_id": str(FIELD), "hours": 6}
    )
    assert is_error is False
    assert "Not enough history" in output


@pytest.mark.parametrize("hours", [0, 73])
def test_forecast_hours_out_of_range_are_rejected(hours):
    _, is_error = _executor(_long_service()).run(
        "get_soil_moisture_forecast", {"field_id": str(FIELD), "hours": hours}
    )
    assert is_error is True


def test_soil_temperature_tool_returns_summary_with_source():
    import json

    from agriflow.forecasting.simulate import simulate_soil_temperature

    start = NOW - timedelta(days=10)

    class TempReadings(FakeReadings):
        def soil_temperature_since(self, field_id, since, depth_cm):
            return [r for r in self.temp if r.observed_at >= since]

    service = ReadingService(FakeFields(), FakeFarms(), TempReadings([], []), clock=lambda: NOW)
    service._readings.temp = simulate_soil_temperature(FIELD, start, 24 * 10, seed=4)
    output, is_error = _executor(service).run(
        "get_soil_temperature", {"field_id": str(FIELD), "days": 7}
    )
    assert is_error is False
    data = json.loads(output)
    assert data["sources"] == ["simulated"]
    assert data["count"] == 168
    assert data["min_c"] <= data["mean_c"] <= data["max_c"]


def test_soil_temperature_tool_is_offered_only_with_reading_service():
    assert "get_soil_temperature" in {d["name"] for d in _executor(_service()).definitions()}
    assert "get_soil_temperature" not in {d["name"] for d in _executor(None).definitions()}


def test_soil_temperature_no_readings_is_a_note():
    output, is_error = _executor(_service()).run(
        "get_soil_temperature", {"field_id": str(FIELD), "days": 7}
    )
    assert is_error is False
    assert "No soil temperature readings" in output


def test_irrigation_summary_totals_and_events():
    from agriflow.domain.timeseries import IrrigationEvent

    field_id = uuid4()
    base = datetime(2026, 12, 1, 6, tzinfo=UTC)

    class FakeIrrigation(FakeReadings):
        def irrigation_since(self, fid, since):
            return [
                IrrigationEvent(field_id=fid, observed_at=base + timedelta(days=d), applied_mm=mm, source="simulated")
                for d, mm in [(0, 12.0), (3, 15.5)]
            ]

    fields = FakeFields()
    fields.get = lambda fid: None  # any field exists
    service = ReadingService(fields, FakeFarms(), FakeIrrigation([], []), clock=lambda: base + timedelta(days=4))
    result = service.irrigation_summary(field_id, days=7)
    assert result["count"] == 2
    assert result["total_applied_mm"] == 27.5
    assert result["sources"] == ["simulated"]
    assert result["last_event"]["applied_mm"] == 15.5


def test_irrigation_tool_offered_and_no_events_is_a_note():
    executor = _executor(_service())
    names = [d["name"] for d in executor.definitions()]
    assert "get_irrigation" in names
    _output, is_error = executor.run("get_irrigation", {"field_id": str(uuid4()), "days": 7})
    assert is_error  # unknown field is an error, not a silent empty answer
    assert "get_irrigation" not in [d["name"] for d in _executor(None).definitions()]
