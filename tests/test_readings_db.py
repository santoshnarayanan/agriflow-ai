"""Soil and weather repository tests against the test database (TimescaleDB hypertables).

Skipped automatically when the database is not reachable (see conftest.py).
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from agriflow.db.aggregates import (
    ADD_SOIL_MOISTURE_DAILY_POLICY_SQL,
    CREATE_SOIL_MOISTURE_DAILY_SQL,
    DROP_SOIL_MOISTURE_DAILY_SQL,
)
from agriflow.domain.farm import Farm
from agriflow.domain.field import Field
from agriflow.forecasting.simulate import (
    simulate_irrigation,
    simulate_soil_moisture,
    simulate_weather,
)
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


@pytest.fixture()
def daily_view(session, engine):
    """Create the soil_moisture_daily continuous aggregate for one test, then drop it.

    Continuous aggregates cannot be created or refreshed inside a transaction block, so these
    statements run on an autocommit connection. The view is dropped after the test so that
    Base.metadata.drop_all (used by the engine fixture) can still drop soil_moisture_readings.
    The test session is rolled back first: an open transaction holds a lock on the view.
    """
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(DROP_SOIL_MOISTURE_DAILY_SQL))
        conn.execute(text(CREATE_SOIL_MOISTURE_DAILY_SQL))
        conn.execute(text(ADD_SOIL_MOISTURE_DAILY_POLICY_SQL))
    yield
    session.rollback()
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(DROP_SOIL_MOISTURE_DAILY_SQL))


def test_daily_aggregate_matches_hourly_readings(session, engine, daily_view):
    _, field = _farm_and_field(session)
    repo = ReadingRepository(session)
    readings = simulate_soil_moisture(field.id, START, 48, seed=1)
    repo.add_soil(readings)

    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("CALL refresh_continuous_aggregate('soil_moisture_daily', NULL, NULL)"))

    days = repo.soil_daily_since(field.id, START, depth_cm=30)
    assert len(days) == 2
    assert [d["readings"] for d in days] == [24, 24]

    first_day = [r.moisture_pct for r in readings if r.observed_at.date() == START.date()]
    assert days[0]["mean_pct"] == pytest.approx(sum(first_day) / len(first_day))
    assert days[0]["min_pct"] == pytest.approx(min(first_day))
    assert days[0]["max_pct"] == pytest.approx(max(first_day))


def test_irrigation_insert_is_idempotent_and_queryable(session):
    _, field = _farm_and_field(session)
    repo = ReadingRepository(session)
    events = simulate_irrigation(field.id, START, days=9, seed=1)
    assert len(events) == 3  # every third day
    assert repo.add_irrigation(events) == 3
    assert repo.add_irrigation(events) == 0
    rows = repo.irrigation_since(field.id, START)
    assert [e.observed_at for e in rows] == [e.observed_at for e in events]
    assert all(12.0 <= e.applied_mm <= 18.0 for e in rows)
