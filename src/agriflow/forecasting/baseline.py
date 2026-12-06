"""Classical forecasting baselines for hourly soil moisture.

Two simple models, chosen so a learner can read every line:

- naive: tomorrow looks like the last reading (persistence).
- seasonal: the last 24 hours' level, plus a daily shape learnt from the training data.
  The daily shape is the average, for each hour of the day, of how far that hour sat
  from its own day's mean.

The numbers come from this code, not from Claude. Claude only explains them. That split
(ML predictions here, LLM explanations in the agent) is the Phase 10 concept.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import pairwise
from statistics import fmean, median

HOUR = timedelta(hours=1)
# The seasonal model needs whole days to learn the daily shape. Two weeks is the least we accept.
MIN_TRAIN_DAYS = 14
MIN_HOLDOUT_HOURS = 24
# Drift (the drying or wetting trend) is carried forward, but each hour it counts for less.
DRIFT_DAMPING = 0.9
DRIFT_DAYS = 14


@dataclass(frozen=True)
class Observation:
    at: datetime
    value: float


@dataclass(frozen=True)
class Backtest:
    holdout_hours: int
    naive_mae: float
    seasonal_mae: float

    @property
    def beats_naive(self) -> bool:
        return self.seasonal_mae < self.naive_mae

    @property
    def improvement_pct(self) -> float:
        """How much lower the seasonal error is than the naive error, in percent."""
        if self.naive_mae == 0:
            return 0.0
        return round(100 * (self.naive_mae - self.seasonal_mae) / self.naive_mae, 1)


def check_hourly(series: list[Observation]) -> None:
    """Raise ValueError unless the series is sorted and has exactly one reading per hour."""
    for earlier, later in pairwise(series):
        if later.at - earlier.at != HOUR:
            raise ValueError(
                f"readings must be hourly with no gaps; got {earlier.at} then {later.at}"
            )


def naive_forecast(train: list[Observation], times: list[datetime]) -> list[float]:
    last = train[-1].value
    return [last for _ in times]


def seasonal_forecast(train: list[Observation], times: list[datetime]) -> list[float]:
    """Anchored on the latest reading, plus the learnt daily shape and a damped drift.

    The shape is the difference between the target hour and the latest reading's hour, so short
    horizons start where persistence does. The drift is the recent trend, damped so it fades with time.
    """
    if len(train) < 24:
        raise ValueError("the seasonal model needs at least 24 readings")

    # Average deviation from each day's mean, grouped by hour of the day.
    deviations: dict[int, list[float]] = {}
    days: dict[date, list[Observation]] = {}
    for obs in train:
        days.setdefault(obs.at.date(), []).append(obs)
    for day_obs in days.values():
        if len(day_obs) != 24:
            continue  # only complete days teach the daily shape
        day_mean = fmean(o.value for o in day_obs)
        for o in day_obs:
            deviations.setdefault(o.at.hour, []).append(o.value - day_mean)
    shape = {hour: fmean(vals) for hour, vals in deviations.items()}

    last = train[-1]
    last_shape = shape.get(last.at.hour, 0.0)
    drift = _drift_per_hour(train)
    out = []
    for t in times:
        steps_ahead = int((t - last.at) / HOUR)
        damped_steps = sum(DRIFT_DAMPING**k for k in range(1, steps_ahead + 1))
        out.append(last.value + shape.get(t.hour, 0.0) - last_shape + drift * damped_steps)
    return out


def _drift_per_hour(train: list[Observation]) -> float:
    """Robust trend: the median day-over-day change in daily means over the last DRIFT_DAYS complete days."""
    by_day: dict[date, list[float]] = {}
    for obs in train:
        by_day.setdefault(obs.at.date(), []).append(obs.value)
    complete = [fmean(vals) for _, vals in sorted(by_day.items()) if len(vals) == 24]
    recent = complete[-(DRIFT_DAYS + 1):]
    changes = [b - a for a, b in pairwise(recent)]
    return median(changes) / 24 if changes else 0.0


def mean_absolute_error(actual: list[float], predicted: list[float]) -> float:
    if len(actual) != len(predicted) or not actual:
        raise ValueError("actual and predicted must be non-empty and the same length")
    return fmean(abs(a - p) for a, p in zip(actual, predicted))


def backtest(series: list[Observation], holdout_hours: int = 168) -> Backtest:
    """Train on everything except the last `holdout_hours`, then score both baselines on that tail."""
    if holdout_hours < MIN_HOLDOUT_HOURS:
        raise ValueError(f"holdout must be at least {MIN_HOLDOUT_HOURS} hours")
    check_hourly(series)
    needed = holdout_hours + MIN_TRAIN_DAYS * 24
    if len(series) < needed:
        raise ValueError(f"need at least {needed} hourly readings for this backtest")

    train, test = series[:-holdout_hours], series[-holdout_hours:]
    times = [o.at for o in test]
    actual = [o.value for o in test]
    return Backtest(
        holdout_hours=holdout_hours,
        naive_mae=mean_absolute_error(actual, naive_forecast(train, times)),
        seasonal_mae=mean_absolute_error(actual, seasonal_forecast(train, times)),
    )


def forecast(series: list[Observation], hours: int) -> list[Observation]:
    """Forecast the next `hours` hours after the last reading, using the seasonal model."""
    if hours < 1:
        raise ValueError("hours must be at least 1")
    check_hourly(series)
    last_at = series[-1].at
    times = [last_at + HOUR * (i + 1) for i in range(hours)]
    values = seasonal_forecast(series, times)
    return [Observation(at=t, value=v) for t, v in zip(times, values)]
