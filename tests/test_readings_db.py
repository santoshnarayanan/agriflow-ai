"""Soil and weather repository tests against the test database (TimescaleDB hypertables).

Skipped automatically when the database is not reachable (see conftest.py).
"""

from datetime import UTC, datetime, timedelta

from agriflow.domain.farm import Farm
from agriflow.domain.field import Field
from agriflow.forecasting.simulate import simulate_soil_moisture, simulate_weather
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.repositories.reading_repository import ReadingRepository

START = datetime(2026, 11, 1, tzinfo=UTC)


def _farm_and_field(session):
    farm = FarmRepository(session).add(Farm(name="Test farm"))
    field = FieldRepository(session).add(Field(farm_id=farm.id, name="North", area_ha=3.0))
    return farm, field


def test_soil_insert_is_idempotent(session):
    _, field = _farm_and_field(session)
    repo = ReadingRepository(session)
    readings = simulate_soil_moisture(field.id, START, 48, seed=1)
    assert repo.add_soil(readings) == 48
    assert repo.add_soil(readings) == 0  # same field, depth and hours: nothing new


def test_soil_query_filters_by_window(session):
    _, field = _farm_and_field(session)
    repo = ReadingRepository(session)
    repo.add_soil(simulate_soil_moisture(field.id, START, 72, seed=1))
    since = START + timedelta(hours=24)
    rows = repo.soil_since(field.id, since, depth_cm=30)
    assert len(rows) == 48
    assert all(r.observed_at >= since for r in rows)


def test_weather_insert_and_query(session):
    farm, _ = _farm_and_field(session)
    repo = ReadingRepository(session)
    assert repo.add_weather(simulate_weather(farm.id, START, 24, seed=2)) == 24
    assert len(repo.weather_since(farm.id, START)) == 24


def test_soil_temperature_insert_is_idempotent_and_queryable(session):
    from agriflow.forecasting.simulate import simulate_soil_temperature

    _, field = _farm_and_field(session)
    repo = ReadingRepository(session)
    readings = simulate_soil_temperature(field.id, START, 48, seed=1)
    assert repo.add_soil_temperature(readings) == 48
    assert repo.add_soil_temperature(readings) == 0
    assert len(repo.soil_temperature_since(field.id, START, depth_cm=30)) == 48
