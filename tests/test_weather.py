"""Open-Meteo forecast client and the weather MCP tool. A mock HTTP transport stands in for
the public service, so no test touches the network."""

import asyncio
import json

import httpx
import pytest

from agriflow.mcp_server import tools
from agriflow.mcp_server.server import mcp
from agriflow.weather.open_meteo import ATTRIBUTION, WeatherUnavailableError, get_forecast

SAMPLE = {
    "timezone": "Asia/Kolkata",
    "current": {"time": "2026-12-21T10:00", "temperature_2m": 19.5, "precipitation": 0.0},
    "daily": {
        "time": ["2026-12-21", "2026-12-22"],
        "precipitation_sum": [0.0, 4.2],
        "temperature_2m_max": [24.1, 22.3],
        "temperature_2m_min": [8.0, 9.5],
    },
}


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_forecast_is_shaped_with_plain_names_and_attribution():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(dict(request.url.params))
        return httpx.Response(200, json=SAMPLE)

    result = get_forecast(30.9, 75.8, days=2, client=_client(handler))

    assert seen["latitude"] == "30.9"
    assert seen["forecast_days"] == "2"
    assert result["now"] == {"time": "2026-12-21T10:00", "temp_c": 19.5, "rain_mm": 0.0}
    assert result["daily"][1] == {"date": "2026-12-22", "rain_mm": 4.2, "temp_max_c": 22.3, "temp_min_c": 9.5}
    assert result["source"] == ATTRIBUTION


@pytest.mark.parametrize("lat, lon, days", [(100, 0, 3), (0, 200, 3), (0, 0, 0), (0, 0, 8)])
def test_bad_inputs_are_refused_before_any_call(lat, lon, days):
    def handler(request):
        raise AssertionError("no call should be made")

    with pytest.raises(ValueError):
        get_forecast(lat, lon, days, client=_client(handler))


def test_service_error_becomes_one_clear_message():
    client = _client(lambda request: httpx.Response(500))
    with pytest.raises(WeatherUnavailableError, match="unavailable right now"):
        get_forecast(30.9, 75.8, client=client)


def test_unreachable_service_becomes_the_same_message():
    def handler(request):
        raise httpx.ConnectError("no route")

    with pytest.raises(WeatherUnavailableError):
        get_forecast(30.9, 75.8, client=_client(handler))


def test_mcp_tool_wraps_the_error_for_the_client(monkeypatch):
    def fail(*args, **kwargs):
        raise WeatherUnavailableError("The weather service is unavailable right now. Try again shortly.")

    monkeypatch.setattr(tools, "get_forecast", fail)
    with pytest.raises(ValueError, match="unavailable"):
        tools.get_weather_forecast(30.9, 75.8)


def test_server_lists_the_weather_tool_as_reaching_outside():
    listed = {t.name: t for t in asyncio.run(mcp.list_tools())}
    assert "get_weather_forecast" in listed
    annotations = listed["get_weather_forecast"].annotations
    assert annotations.readOnlyHint is True
    assert annotations.openWorldHint is True
    assert json.dumps(listed["get_weather_forecast"].inputSchema)
