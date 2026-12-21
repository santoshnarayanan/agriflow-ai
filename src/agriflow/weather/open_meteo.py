"""Forecast client for Open-Meteo: a public REST API that returns JSON.

CCA topics: external dependencies fail, so every call has a timeout, every failure becomes one
clear error, and the inputs are checked before anything is sent.

Attribution: Open-Meteo asks for credit under CC BY 4.0. The tool result carries it.
"""

from typing import Any

import httpx

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
ATTRIBUTION = "Weather data by Open-Meteo.com (CC BY 4.0)"
TIMEOUT_SECONDS = 10.0
MAX_DAYS = 7


class WeatherUnavailableError(Exception):
    """The forecast service could not be reached or sent an error."""


def get_forecast(
    latitude: float,
    longitude: float,
    days: int = 3,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")
    if not 1 <= days <= MAX_DAYS:
        raise ValueError(f"Days must be between 1 and {MAX_DAYS}.")

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,precipitation",
        "daily": "precipitation_sum,temperature_2m_max,temperature_2m_min",
        "forecast_days": days,
        "timezone": "auto",
    }
    own_client = client is None
    http = client or httpx.Client(timeout=TIMEOUT_SECONDS)
    try:
        response = http.get(OPEN_METEO_URL, params=params)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise WeatherUnavailableError(
            "The weather service is unavailable right now. Try again shortly."
        ) from exc
    finally:
        if own_client:
            http.close()
    return _shape(data, latitude, longitude)


def _shape(data: dict[str, Any], latitude: float, longitude: float) -> dict[str, Any]:
    """Keep the fields a farmer needs, in plain names and units."""
    current = data.get("current", {})
    daily = data.get("daily", {})
    days = [
        {
            "date": day,
            "rain_mm": rain,
            "temp_max_c": hi,
            "temp_min_c": lo,
        }
        for day, rain, hi, lo in zip(
            daily.get("time", []),
            daily.get("precipitation_sum", []),
            daily.get("temperature_2m_max", []),
            daily.get("temperature_2m_min", []),
            strict=False,
        )
    ]
    return {
        "latitude": latitude,
        "longitude": longitude,
        "timezone": data.get("timezone"),
        "now": {
            "time": current.get("time"),
            "temp_c": current.get("temperature_2m"),
            "rain_mm": current.get("precipitation"),
        },
        "daily": days,
        "source": ATTRIBUTION,
    }
