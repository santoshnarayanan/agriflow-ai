"""Read-only reading endpoints (Phase 10) against the test database.

The service reads the clock, so the simulated history is built to end at the current time.
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text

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


def _seed_history(session, days: int = 60):
    """One farm and field with `days` of hourly soil moisture, weather and irrigation."""
    farm = FarmRepository(session).add(Farm(name="Demo farm"))
    field = FieldRepository(session).add(Field(farm_id=farm.id, name="North", area_ha=3.0))
    start = (datetime.now(UTC) - timedelta(days=days)).replace(minute=0, second=0, microsecond=0)
    repo = ReadingRepository(session)
    repo.add_soil(simulate_soil_moisture(field.id, start, days * 24, seed=1))
    repo.add_weather(simulate_weather(farm.id, start, days * 24, seed=2))
    repo.add_irrigation(simulate_irrigation(field.id, start, days=days, seed=3))
    return farm, field


def test_soil_moisture_summary_is_labelled_simulated(client, session):
    _, field = _seed_history(session)
    body = client.get(f"/fields/{field.id}/soil-moisture?days=7").json()
    assert body["sources"] == ["simulated"]
    assert body["count"] > 0
    assert "mean_pct" in body


def test_soil_moisture_forecast_returns_requested_hours(client, session):
    _, field = _seed_history(session)
    body = client.get(f"/fields/{field.id}/soil-moisture/forecast?hours=24").json()
    assert len(body["forecast"]) == 24
    assert body["sources"] == ["simulated"]
    assert "reliability_check_7_days" in body


def test_scorecard_reports_error_and_says_what_it_measures(client, session):
    _, field = _seed_history(session)
    body = client.get(f"/fields/{field.id}/soil-moisture/scorecard?holdout_hours=168").json()
    assert body["holdout_hours"] == 168
    assert body["naive_mae_pct"] >= 0
    assert body["model_mae_pct"] >= 0
    assert isinstance(body["model_beats_naive"], bool)
    assert "not the 24-hour test" in body["note"]


def test_scorecard_with_too_little_history_is_a_422(client, session):
    farm = FarmRepository(session).add(Farm(name="Empty farm"))
    field = FieldRepository(session).add(Field(farm_id=farm.id, name="Bare", area_ha=1.0))
    response = client.get(f"/fields/{field.id}/soil-moisture/scorecard")
    assert response.status_code == 422


def test_irrigation_and_weather_endpoints(client, session):
    farm, field = _seed_history(session)
    irrigation = client.get(f"/fields/{field.id}/irrigation?days=14").json()
    assert irrigation["count"] > 0
    assert irrigation["sources"] == ["simulated"]

    weather = client.get(f"/farms/{farm.id}/weather?days=7").json()
    assert weather["count"] > 0
    assert weather["sources"] == ["simulated"]


def test_soil_temperature_endpoint(client, session):
    from agriflow.forecasting.simulate import simulate_soil_temperature

    _, field = _seed_history(session)
    start = (datetime.now(UTC) - timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
    ReadingRepository(session).add_soil_temperature(
        simulate_soil_temperature(field.id, start, 48, seed=4)
    )
    body = client.get(f"/fields/{field.id}/soil-temperature?days=7").json()
    assert body["sources"] == ["simulated"]


def test_unknown_field_and_bad_query_are_rejected(client):
    assert client.get(f"/fields/{uuid4()}/soil-moisture").status_code == 404
    assert client.get(f"/fields/{uuid4()}/soil-moisture?days=0").status_code == 422
    assert client.get(f"/fields/{uuid4()}/soil-moisture/forecast?hours=73").status_code == 422


def test_daily_endpoint_reads_the_aggregate(client, session, engine, daily_view):
    _, field = _seed_history(session)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("CALL refresh_continuous_aggregate('soil_moisture_daily', NULL, NULL)"))

    body = client.get(f"/fields/{field.id}/soil-moisture/daily?days=30").json()
    assert body["count"] > 0
    for day in body["daily"]:
        assert day["min_pct"] <= day["mean_pct"] <= day["max_pct"]
        assert 1 <= day["readings"] <= 24  # the first and last days are partial
    assert [d["day"] for d in body["daily"]] == sorted(d["day"] for d in body["daily"])


def test_daily_endpoint_for_field_without_readings_says_so(client, session, daily_view):
    farm = FarmRepository(session).add(Farm(name="Quiet farm"))
    field = FieldRepository(session).add(Field(farm_id=farm.id, name="Empty", area_ha=1.0))
    body = client.get(f"/fields/{field.id}/soil-moisture/daily?days=30").json()
    assert body["count"] == 0
    assert "No daily soil moisture" in body["note"]
