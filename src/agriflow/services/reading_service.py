"""Reading use cases: short summaries for the agent, and a backtest of the soil forecast.

Summaries are computed here, not by Claude, so the numbers are exact. Claude reads them and explains.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from statistics import fmean
from uuid import UUID

from agriflow.domain.timeseries import SoilMoistureReading, WeatherReading
from agriflow.forecasting.baseline import Backtest, Observation, backtest, forecast
from agriflow.forecasting.simulate import DEFAULT_DEPTH_CM
from agriflow.repositories.reading_repository import ReadingRepository
from agriflow.services.errors import BusinessRuleError
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService

MAX_DAYS = 30
MAX_FORECAST_HOURS = 72
# The backtest needs about two months of hourly soil readings.
BACKTEST_HISTORY_DAYS = 60
MAX_EVENTS_SHOWN = 20


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _daily(rows, value, combine) -> list[dict]:
    """Group readings by UTC day and combine each day's values (mean for levels, sum for rain)."""
    by_day: dict[str, list[float]] = {}
    for r in rows:
        by_day.setdefault(r.observed_at.date().isoformat(), []).append(value(r))
    return [{"date": day, "value": round(combine(vals), 1)} for day, vals in sorted(by_day.items())]


class ReadingService:
    def __init__(
        self,
        fields: FieldService,
        farms: FarmService,
        readings: ReadingRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._fields = fields
        self._farms = farms
        self._readings = readings
        self._clock = clock

    def _since(self, days: int) -> datetime:
        if not 1 <= days <= MAX_DAYS:
            raise BusinessRuleError(f"days must be between 1 and {MAX_DAYS}")
        return self._clock() - timedelta(days=days)

    def soil_moisture_summary(self, field_id: UUID, days: int = 7) -> dict:
        self._fields.get(field_id)  # raises NotFoundError for an unknown field
        rows: list[SoilMoistureReading] = self._readings.soil_since(
            field_id, self._since(days), DEFAULT_DEPTH_CM
        )
        base = {"field_id": str(field_id), "depth_cm": DEFAULT_DEPTH_CM, "days": days}
        if not rows:
            return {**base, "count": 0, "note": "No soil moisture readings in this period."}
        values = [r.moisture_pct for r in rows]
        latest = rows[-1]
        return {
            **base,
            "count": len(rows),
            "sources": sorted({r.source for r in rows}),
            "latest": {
                "observed_at": latest.observed_at.isoformat(),
                "moisture_pct": latest.moisture_pct,
            },
            "min_pct": round(min(values), 1),
            "max_pct": round(max(values), 1),
            "mean_pct": round(fmean(values), 1),
            "daily_mean_pct": _daily(rows, lambda r: r.moisture_pct, fmean),
        }

    def soil_temperature_summary(self, field_id: UUID, days: int = 7) -> dict:
        self._fields.get(field_id)
        rows = self._readings.soil_temperature_since(field_id, self._since(days), DEFAULT_DEPTH_CM)
        base = {"field_id": str(field_id), "depth_cm": DEFAULT_DEPTH_CM, "days": days}
        if not rows:
            return {**base, "count": 0, "note": "No soil temperature readings in this period."}
        values = [r.temperature_c for r in rows]
        latest = rows[-1]
        return {
            **base,
            "count": len(rows),
            "sources": sorted({r.source for r in rows}),
            "latest": {
                "observed_at": latest.observed_at.isoformat(),
                "temperature_c": latest.temperature_c,
            },
            "min_c": round(min(values), 1),
            "max_c": round(max(values), 1),
            "mean_c": round(fmean(values), 1),
            "daily_mean_c": _daily(rows, lambda r: r.temperature_c, fmean),
        }

    def irrigation_summary(self, field_id: UUID, days: int = 14) -> dict:
        self._fields.get(field_id)
        events = self._readings.irrigation_since(field_id, self._since(days))
        base = {"field_id": str(field_id), "days": days}
        if not events:
            return {**base, "count": 0, "note": "No irrigation events in this period."}
        return {
            **base,
            "count": len(events),
            "sources": sorted({e.source for e in events}),
            "total_applied_mm": round(sum(e.applied_mm for e in events), 1),
            "last_event": {
                "observed_at": events[-1].observed_at.isoformat(),
                "applied_mm": events[-1].applied_mm,
            },
            "events": [
                {"observed_at": e.observed_at.isoformat(), "applied_mm": e.applied_mm}
                for e in events[-MAX_EVENTS_SHOWN:]
            ],
        }

    def weather_summary(self, farm_id: UUID, days: int = 7) -> dict:
        self._farms.get(farm_id)  # raises NotFoundError for an unknown farm
        rows: list[WeatherReading] = self._readings.weather_since(farm_id, self._since(days))
        base = {"farm_id": str(farm_id), "days": days}
        if not rows:
            return {**base, "count": 0, "note": "No weather readings in this period."}
        return {
            **base,
            "count": len(rows),
            "sources": sorted({r.source for r in rows}),
            "total_rain_mm": round(sum(r.rain_mm for r in rows), 1),
            "min_temp_c": round(min(r.temp_c for r in rows), 1),
            "max_temp_c": round(max(r.temp_c for r in rows), 1),
            "mean_humidity_pct": round(fmean(r.humidity_pct for r in rows), 1),
            "daily_rain_mm": _daily(rows, lambda r: r.rain_mm, sum),
        }

    def soil_moisture_daily(self, field_id: UUID, days: int = 30) -> dict:
        """Daily mean, min and max from the soil_moisture_daily continuous aggregate.

        TimescaleDB refreshes the aggregate hourly, so the most recent hour may be missing.
        """
        self._fields.get(field_id)
        since = self._since(days)
        rows = self._readings.soil_daily_since(field_id, since, DEFAULT_DEPTH_CM)
        base = {"field_id": str(field_id), "depth_cm": DEFAULT_DEPTH_CM, "days": days}
        if not rows:
            return {**base, "count": 0, "note": "No daily soil moisture in this period."}
        return {
            **base,
            "count": len(rows),
            "daily": [
                {
                    "day": r["day"].date().isoformat(),
                    "mean_pct": round(float(r["mean_pct"]), 1),
                    "min_pct": round(float(r["min_pct"]), 1),
                    "max_pct": round(float(r["max_pct"]), 1),
                    "readings": int(r["readings"]),
                }
                for r in rows
            ],
        }

    def soil_moisture_forecast(self, field_id: UUID, hours: int = 24) -> dict:
        """Forecast the next `hours` of soil moisture, with the backtest that says how far to trust it."""
        if not 1 <= hours <= MAX_FORECAST_HOURS:
            raise BusinessRuleError(f"hours must be between 1 and {MAX_FORECAST_HOURS}")
        self._fields.get(field_id)
        rows = self._readings.soil_since(
            field_id, self._clock() - timedelta(days=BACKTEST_HISTORY_DAYS), DEFAULT_DEPTH_CM
        )
        base = {"field_id": str(field_id), "depth_cm": DEFAULT_DEPTH_CM, "hours": hours}
        if not rows:
            return {**base, "note": "No soil moisture readings to forecast from."}
        series = [Observation(at=r.observed_at, value=r.moisture_pct) for r in rows]
        try:
            predicted = forecast(series, hours)
            result = backtest(series, holdout_hours=168)
        except ValueError as exc:
            return {**base, "note": f"Not enough history to forecast reliably: {exc}"}
        return {
            **base,
            "model": "seasonal profile anchored on the latest reading, with damped drift",
            "sources": sorted({r.source for r in rows}),
            "last_observed_at": series[-1].at.isoformat(),
            "forecast": [
                {"at": p.at.isoformat(), "moisture_pct": round(p.value, 1)} for p in predicted
            ],
            "reliability_check_7_days": {
                "naive_mae_pct": round(result.naive_mae, 2),
                "model_mae_pct": round(result.seasonal_mae, 2),
                "model_beats_naive": result.beats_naive,
                "note": (
                    "Measured on the last 7 days of stored readings. Forecasts can be wrong "
                    "after rain; treat them as an estimate."
                ),
            },
        }

    def soil_moisture_scorecard(self, field_id: UUID, holdout_hours: int = 168) -> dict:
        """The backtest as a plain summary: how the seasonal model compares with 'same as now'."""
        result = self.soil_moisture_backtest(field_id, holdout_hours)
        return {
            "field_id": str(field_id),
            "holdout_hours": result.holdout_hours,
            "naive_mae_pct": round(result.naive_mae, 2),
            "model_mae_pct": round(result.seasonal_mae, 2),
            "model_beats_naive": result.beats_naive,
            "improvement_pct": result.improvement_pct,
            "note": (
                "Error over one holdout window of stored readings. This is not the 24-hour test "
                "across many simulated seeds described in docs/phases.md."
            ),
        }

    def soil_moisture_backtest(self, field_id: UUID, holdout_hours: int = 168) -> Backtest:
        """Score the soil moisture forecast on the last `holdout_hours` of stored readings."""
        self._fields.get(field_id)
        rows = self._readings.soil_since(
            field_id, self._clock() - timedelta(days=BACKTEST_HISTORY_DAYS), DEFAULT_DEPTH_CM
        )
        series = [Observation(at=r.observed_at, value=r.moisture_pct) for r in rows]
        try:
            return backtest(series, holdout_hours)
        except ValueError as exc:
            raise BusinessRuleError(str(exc)) from exc
