"""Forecast baseline tests. Pure Python: no database, no network.

CCA topic: measure a model against a simple baseline on held-out data before trusting it.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from agriflow.forecasting.baseline import (
    Observation,
    backtest,
    forecast,
    mean_absolute_error,
    naive_forecast,
    seasonal_forecast,
)
from agriflow.forecasting.simulate import simulate_soil_moisture

START = datetime(2026, 10, 1, tzinfo=UTC)
FIELD = UUID(int=1)


def _simulated_series(seed: int, hours: int = 24 * 60) -> list[Observation]:
    rows = simulate_soil_moisture(FIELD, START, hours, seed)
    return [Observation(at=r.observed_at, value=r.moisture_pct) for r in rows]


# Revised done-when (docs/phases.md, Phase 10). Set after seeing the results on fresh seeds, so it
# is a decision the user owns, not a bar the model was tuned to pass.
REVISED_MIN_WIN_RATE_24H = 0.6
FRESH_SEEDS = range(200, 400)


def test_seasonal_beats_naive_on_most_fresh_seeds_at_24_hours():
    wins = sum(
        backtest(_simulated_series(seed), holdout_hours=24).beats_naive for seed in FRESH_SEEDS
    )
    assert wins / len(FRESH_SEEDS) >= REVISED_MIN_WIN_RATE_24H, f"beats naive on {wins}/{len(FRESH_SEEDS)}"


def test_backtest_rejects_gaps_in_hourly_readings():
    series = _simulated_series(1, hours=24 * 30)
    del series[500]
    with pytest.raises(ValueError, match="hourly"):
        backtest(series, holdout_hours=168)


def test_backtest_needs_enough_history():
    series = _simulated_series(1, hours=24 * 10)
    with pytest.raises(ValueError, match="at least"):
        backtest(series, holdout_hours=168)


def test_holdout_must_be_at_least_a_day():
    with pytest.raises(ValueError, match="at least 24"):
        backtest(_simulated_series(1), holdout_hours=12)


def test_forecast_continues_hourly_after_last_reading():
    series = _simulated_series(2, hours=24 * 20)
    out = forecast(series, hours=6)
    assert [o.at for o in out] == [series[-1].at + timedelta(hours=i) for i in range(1, 7)]


def test_seasonal_model_needs_a_full_day_of_readings():
    short = [Observation(at=START + timedelta(hours=i), value=30.0) for i in range(10)]
    with pytest.raises(ValueError, match="24"):
        seasonal_forecast(short, [START + timedelta(hours=10)])


def test_naive_forecast_repeats_last_value():
    train = [Observation(at=START + timedelta(hours=i), value=float(i)) for i in range(5)]
    assert naive_forecast(train, [START + timedelta(hours=5), START + timedelta(hours=6)]) == [4.0, 4.0]


def test_mean_absolute_error():
    assert mean_absolute_error([1.0, 3.0], [2.0, 1.0]) == pytest.approx(1.5)
    with pytest.raises(ValueError):
        mean_absolute_error([1.0], [1.0, 2.0])


def test_improvement_pct_is_relative_to_naive():
    from agriflow.forecasting.baseline import Backtest

    assert Backtest(168, naive_mae=2.0, seasonal_mae=1.5).improvement_pct == 25.0
