"""The MCP server: registers the read-only tools and opens a database session for each call."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from sqlalchemy.orm import Session

from agriflow.db.session import get_session_factory
from agriflow.mcp_server import tools

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)
# Reads from a public service outside this app, so it is marked as reaching the open world.
EXTERNAL_READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True
)

mcp = FastMCP(
    "agriflow",
    instructions=(
        "Read-only access to AGRIFLOW-AI: farms, their fields and crops, the saved "
        "nightly-batch recommendation for each field, soil moisture and irrigation history, "
        "and live weather. Nothing here changes data or calls Claude."
    ),
)


@contextmanager
def _session() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@mcp.tool(annotations=READ_ONLY)
def list_farms() -> list[dict[str, Any]]:
    """List every farm with its id, name and region. Start here to find a farm id."""
    with _session() as session:
        return tools.list_farms(session)


@mcp.tool(annotations=READ_ONLY)
def list_fields(farm_id: UUID) -> list[dict[str, Any]]:
    """List the fields on one farm, with their ids, areas and soil types."""
    with _session() as session:
        return tools.list_fields(session, farm_id)


@mcp.tool(annotations=READ_ONLY)
def get_field(field_id: UUID) -> dict[str, Any]:
    """Get one field, with its crops and their sowing and harvest dates."""
    with _session() as session:
        return tools.get_field(session, field_id)


@mcp.tool(annotations=READ_ONLY)
def get_batch_answer(field_id: UUID) -> dict[str, Any] | None:
    """Get the newest saved nightly-batch recommendation for a field, with a stale flag.

    Returns null when no batch answer has been saved. stale is true when the field changed
    after the batch was sent, so the answer may no longer match it.
    """
    with _session() as session:
        return tools.get_batch_answer(session, field_id)


@mcp.tool(annotations=READ_ONLY)
def soil_moisture_summary(field_id: UUID, days: int = 7) -> dict[str, Any]:
    """Get soil moisture for a field over the last 1 to 30 days: the latest reading, the range,
    and a daily average. Use it to judge whether a field is dry.

    Values are volumetric water content in percent, at the standard sensor depth.
    """
    with _session() as session:
        return tools.soil_moisture_summary(session, field_id, days)


@mcp.tool(annotations=READ_ONLY)
def irrigation_summary(field_id: UUID, days: int = 14) -> dict[str, Any]:
    """Get the watering events for a field over the last 1 to 30 days, with the total water applied
    in millimetres. Use it to see when a field was last irrigated.
    """
    with _session() as session:
        return tools.irrigation_summary(session, field_id, days)


@mcp.tool(annotations=EXTERNAL_READ)
def get_farm_weather(farm_id: UUID, days: int = 3) -> dict[str, Any]:
    """Get the live weather for a farm, using the latitude and longitude stored on it.

    Use this when the user asks about the weather at a farm. If the farm has no coordinates yet,
    the result says so. Calls Open-Meteo, a public service.
    """
    with _session() as session:
        return tools.get_farm_weather(session, farm_id, days)


@mcp.resource("agriflow://farms/summary", mime_type="text/plain")
def farm_summary() -> str:
    """Every farm and its fields, with areas and soil types. Read-only."""
    with _session() as session:
        return tools.farm_summary_text(session)


@mcp.prompt()
def morning_review() -> str:
    """A ready-made check of every farm: which fields may need water, and what the weather is doing."""
    return (
        "Do a morning review of AGRIFLOW-AI. Use list_farms to find every farm. For each field on "
        "each farm (list_fields), call soil_moisture_summary with days=3 and irrigation_summary with "
        "days=7. For each farm that has coordinates, call get_farm_weather. Then report: which fields "
        "look dry and need checking, which were watered recently, and what rain is forecast. Say when "
        "a farm has no weather coordinates or a field has no readings. Do not invent numbers."
    )


@mcp.tool(annotations=EXTERNAL_READ)
def get_weather_forecast(latitude: float, longitude: float, days: int = 3) -> dict[str, Any]:
    """Get the live weather for a place: now, and a daily outlook for up to 7 days.

    Uses Open-Meteo, a public service, so it needs the latitude and longitude (decimal degrees).
    Returns rain in millimetres and temperatures in degrees Celsius.
    """
    return tools.get_weather_forecast(latitude, longitude, days)


def run() -> None:
    """Serve over stdio, which is how Claude Desktop starts a local MCP server."""
    mcp.run()
