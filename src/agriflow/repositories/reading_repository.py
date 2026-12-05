"""Reading repository: the only code that queries the soil and weather hypertables."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from agriflow.db.aggregates import SOIL_MOISTURE_DAILY
from agriflow.db.models import IrrigationRow, SoilMoistureRow, SoilTemperatureRow, WeatherRow
from agriflow.domain.timeseries import (
    IrrigationEvent,
    SoilMoistureReading,
    SoilTemperatureReading,
    WeatherReading,
)


class ReadingRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_soil(self, readings: list[SoilMoistureReading]) -> int:
        """Insert readings. A reading already stored for the same field, depth and hour is skipped."""
        if not readings:
            return 0
        stmt = (
            insert(SoilMoistureRow)
            .values([r.model_dump() for r in readings])
            .on_conflict_do_nothing(index_elements=["field_id", "depth_cm", "observed_at"])
            .returning(SoilMoistureRow.observed_at)
        )
        # Count the rows actually inserted. rowcount is not reliable for multi-row inserts.
        inserted = len(self._session.execute(stmt).all())
        self._session.commit()
        return inserted

    def add_soil_temperature(self, readings: list[SoilTemperatureReading]) -> int:
        if not readings:
            return 0
        stmt = (
            insert(SoilTemperatureRow)
            .values([r.model_dump() for r in readings])
            .on_conflict_do_nothing(index_elements=["field_id", "depth_cm", "observed_at"])
            .returning(SoilTemperatureRow.observed_at)
        )
        inserted = len(self._session.execute(stmt).all())
        self._session.commit()
        return inserted

    def soil_temperature_since(
        self, field_id: UUID, since: datetime, depth_cm: int
    ) -> list[SoilTemperatureReading]:
        stmt = (
            select(SoilTemperatureRow)
            .where(
                SoilTemperatureRow.field_id == field_id,
                SoilTemperatureRow.depth_cm == depth_cm,
                SoilTemperatureRow.observed_at >= since,
            )
            .order_by(SoilTemperatureRow.observed_at)
        )
        return [
            SoilTemperatureReading(
                field_id=r.field_id,
                observed_at=r.observed_at,
                depth_cm=r.depth_cm,
                temperature_c=r.temperature_c,
                source=r.source,
            )
            for r in self._session.scalars(stmt).all()
        ]

    def add_weather(self, readings: list[WeatherReading]) -> int:
        if not readings:
            return 0
        stmt = (
            insert(WeatherRow)
            .values([r.model_dump() for r in readings])
            .on_conflict_do_nothing(index_elements=["farm_id", "observed_at"])
            .returning(WeatherRow.observed_at)
        )
        inserted = len(self._session.execute(stmt).all())
        self._session.commit()
        return inserted

    def soil_since(self, field_id: UUID, since: datetime, depth_cm: int) -> list[SoilMoistureReading]:
        stmt = (
            select(SoilMoistureRow)
            .where(
                SoilMoistureRow.field_id == field_id,
                SoilMoistureRow.depth_cm == depth_cm,
                SoilMoistureRow.observed_at >= since,
            )
            .order_by(SoilMoistureRow.observed_at)
        )
        return [
            SoilMoistureReading(
                field_id=r.field_id,
                observed_at=r.observed_at,
                depth_cm=r.depth_cm,
                moisture_pct=r.moisture_pct,
                source=r.source,
            )
            for r in self._session.scalars(stmt).all()
        ]

    def soil_daily_since(self, field_id: UUID, since: datetime, depth_cm: int) -> list[dict]:
        """Daily mean, min and max from the soil_moisture_daily continuous aggregate."""
        stmt = text(
            f"SELECT day, mean_pct, min_pct, max_pct, readings FROM {SOIL_MOISTURE_DAILY} "
            "WHERE field_id = :field_id AND depth_cm = :depth_cm AND day >= :since "
            "ORDER BY day"
        )
        rows = self._session.execute(
            stmt, {"field_id": field_id, "depth_cm": depth_cm, "since": since}
        ).mappings()
        return [dict(r) for r in rows]

    def add_irrigation(self, events: list[IrrigationEvent]) -> int:
        """Insert irrigation events. An event already stored for the same field and time is skipped."""
        if not events:
            return 0
        stmt = (
            insert(IrrigationRow)
            .values([e.model_dump() for e in events])
            .on_conflict_do_nothing(index_elements=["field_id", "observed_at"])
            .returning(IrrigationRow.observed_at)
        )
        inserted = len(self._session.execute(stmt).all())
        self._session.commit()
        return inserted

    def irrigation_since(self, field_id: UUID, since: datetime) -> list[IrrigationEvent]:
        stmt = (
            select(IrrigationRow)
            .where(IrrigationRow.field_id == field_id, IrrigationRow.observed_at >= since)
            .order_by(IrrigationRow.observed_at)
        )
        return [
            IrrigationEvent(
                field_id=r.field_id,
                observed_at=r.observed_at,
                applied_mm=r.applied_mm,
                source=r.source,
            )
            for r in self._session.scalars(stmt).all()
        ]

    def weather_since(self, farm_id: UUID, since: datetime) -> list[WeatherReading]:
        stmt = (
            select(WeatherRow)
            .where(WeatherRow.farm_id == farm_id, WeatherRow.observed_at >= since)
            .order_by(WeatherRow.observed_at)
        )
        return [
            WeatherReading(
                farm_id=r.farm_id,
                observed_at=r.observed_at,
                temp_c=r.temp_c,
                rain_mm=r.rain_mm,
                humidity_pct=r.humidity_pct,
                source=r.source,
            )
            for r in self._session.scalars(stmt).all()
        ]
