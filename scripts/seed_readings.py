"""Load simulated soil moisture and weather for every field and farm (Phase 10).

Run after the migrations: python scripts/seed_readings.py --days 60
Every row is labelled source='simulated'. Rerunning skips hours already stored for the same key.
"""

import argparse
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from agriflow.db.models import FarmRow, FieldRow
from agriflow.db.session import get_session_factory
from agriflow.forecasting.simulate import (
    simulate_irrigation,
    simulate_soil_moisture,
    simulate_soil_temperature,
    simulate_weather,
)
from agriflow.repositories.reading_repository import ReadingRepository


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed simulated soil and weather readings.")
    parser.add_argument("--days", type=int, default=60, help="How many days of hourly readings")
    args = parser.parse_args()

    end = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=args.days)
    hours = args.days * 24

    soil_total = 0
    weather_total = 0
    with get_session_factory()() as session:
        repo = ReadingRepository(session)
        for field in session.scalars(select(FieldRow)).all():
            seed = field.id.int % (2**31)  # the same field always gets the same simulated series
            soil_total += repo.add_soil(simulate_soil_moisture(field.id, start, hours, seed))
            repo.add_soil_temperature(simulate_soil_temperature(field.id, start, hours, seed))
            repo.add_irrigation(simulate_irrigation(field.id, start, args.days, seed))
        for farm in session.scalars(select(FarmRow)).all():
            seed = farm.id.int % (2**31)
            weather_total += repo.add_weather(simulate_weather(farm.id, start, hours, seed))

    print(f"Stored {soil_total} soil and {weather_total} weather readings, and irrigation events (source: simulated).")


if __name__ == "__main__":
    main()
