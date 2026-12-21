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
        "Read-only access to AGRIFLOW-AI: farms, their fields and crops, and the saved "
        "nightly-batch recommendation for each field. Nothing here changes data or calls Claude."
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
