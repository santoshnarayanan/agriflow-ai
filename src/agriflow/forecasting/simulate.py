"""Simulated soil moisture and weather, for development and tests until real sensors exist.

Every row this module makes is labelled source="simulated", so no answer can present it as
a real sensor reading. The output is deterministic for a given seed.

The model: moisture dries slowly each hour, rain events add water, and a small daily cycle
(drier in the afternoon) rides on top, plus noise.
"""

import math
import random
from datetime import datetime, timedelta
from uuid import UUID

from agriflow.domain.timeseries import (
    IrrigationEvent,
    SoilMoistureReading,
    SoilTemperatureReading,
    WeatherReading,
)

SIMULATED = "simulated"
DEFAULT_DEPTH_CM = 30


def simulate_soil_moisture(
    field_id: UUID, start: datetime, hours: int, seed: int, depth_cm: int = DEFAULT_DEPTH_CM
) -> list[SoilMoistureReading]:
    rng = random.Random(seed)
    level = 30.0
    readings: list[SoilMoistureReading] = []
    for i in range(hours):
        at = start + timedelta(hours=i)
        level -= 0.04  # slow drying
        if rng.random() < 0.02:  # a rain event adds water
            level += rng.uniform(3.0, 9.0)
        level = min(max(level, 12.0), 45.0)
        daily = -0.8 * math.cos(2 * math.pi * (at.hour - 15) / 24)  # driest around 15:00
        value = min(max(level + daily + rng.gauss(0, 0.3), 0.0), 100.0)
        readings.append(
            SoilMoistureReading(
                field_id=field_id,
                observed_at=at,
                depth_cm=depth_cm,
                moisture_pct=round(value, 2),
                source=SIMULATED,
            )
        )
    return readings


def simulate_soil_temperature(
    field_id: UUID, start: datetime, hours: int, seed: int, depth_cm: int = DEFAULT_DEPTH_CM
) -> list[SoilTemperatureReading]:
    """Soil warms through the day and cools at night, a little behind the air."""
    rng = random.Random(seed)
    readings: list[SoilTemperatureReading] = []
    for i in range(hours):
        at = start + timedelta(hours=i)
        daily = 14 + 6 * math.sin(2 * math.pi * (at.hour - 10) / 24)  # warmest around 16:00
        value = daily + rng.gauss(0, 0.3)
        readings.append(
            SoilTemperatureReading(
                field_id=field_id,
                observed_at=at,
                depth_cm=depth_cm,
                temperature_c=round(value, 2),
                source=SIMULATED,
            )
        )
    return readings


def simulate_weather(farm_id: UUID, start: datetime, hours: int, seed: int) -> list[WeatherReading]:
    rng = random.Random(seed)
    readings: list[WeatherReading] = []
    for i in range(hours):
        at = start + timedelta(hours=i)
        daily_temp = 22 + 7 * math.sin(2 * math.pi * (at.hour - 9) / 24)
        rain = rng.uniform(0, 6) if rng.random() < 0.03 else 0.0
        readings.append(
            WeatherReading(
                farm_id=farm_id,
                observed_at=at,
                temp_c=round(daily_temp + rng.gauss(0, 0.8), 1),
                rain_mm=round(rain, 1),
                humidity_pct=round(min(max(70 - (daily_temp - 22) * 2 + rng.gauss(0, 3), 20), 100), 1),
                source=SIMULATED,
            )
        )
    return readings


def simulate_irrigation(
    field_id: UUID, start: datetime, days: int, seed: int
) -> list[IrrigationEvent]:
    """Water every third day at 06:00, 12 to 18 mm each time."""
    rng = random.Random(seed)
    first = start.replace(hour=6, minute=0, second=0, microsecond=0)
    events: list[IrrigationEvent] = []
    for day in range(0, days, 3):
        events.append(
            IrrigationEvent(
                field_id=field_id,
                observed_at=first + timedelta(days=day),
                applied_mm=round(rng.uniform(12.0, 18.0), 1),
                source=SIMULATED,
            )
        )
    return events
