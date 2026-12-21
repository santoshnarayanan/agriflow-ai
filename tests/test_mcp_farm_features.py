"""MCP farm features (Phase 11): farm coordinates, the farm weather tool, the farm summary resource,
and the morning review prompt. The weather call is replaced by a stub, so no test uses the network."""

import asyncio

import pydantic
import pytest
from sqlalchemy.orm import Session

from agriflow.domain.farm import Farm
from agriflow.mcp_server import tools
from agriflow.mcp_server.server import mcp
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService


def test_farm_keeps_its_coordinates(session: Session):
    service = FarmService(FarmRepository(session))
    farm = service.create("Green Valley", "Punjab", latitude=30.9, longitude=75.83)
    stored = FarmRepository(session).get(farm.id)
    assert (stored.latitude, stored.longitude) == (30.9, 75.83)


def test_coordinates_are_optional(session: Session):
    farm = FarmService(FarmRepository(session)).create("No Coords")
    assert farm.latitude is None and farm.longitude is None


def test_out_of_range_coordinates_are_refused():
    with pytest.raises(pydantic.ValidationError):
        Farm(name="Bad", latitude=120)


def test_farm_weather_without_coordinates_says_how_to_fix_it(session: Session):
    farm = FarmService(FarmRepository(session)).create("No Coords")
    with pytest.raises(ValueError, match="has no coordinates yet"):
        tools.get_farm_weather(session, farm.id)


def test_farm_weather_uses_the_farm_coordinates(session: Session, monkeypatch):
    farm = FarmService(FarmRepository(session)).create(
        "Green Valley", latitude=30.9, longitude=75.83
    )
    seen = {}

    def fake_forecast(latitude, longitude, days):
        seen.update(latitude=latitude, longitude=longitude, days=days)
        return {"daily": [], "source": "stub"}

    monkeypatch.setattr(tools, "get_forecast", fake_forecast)
    result = tools.get_farm_weather(session, farm.id, days=2)

    assert seen == {"latitude": 30.9, "longitude": 75.83, "days": 2}
    assert result["farm"]["name"] == "Green Valley"
    assert result["source"] == "stub"


def test_farm_summary_lists_farms_and_fields(session: Session):
    farm = FarmService(FarmRepository(session)).create("Green Valley", "Punjab")
    FieldService(FarmRepository(session), FieldRepository(session)).create(
        farm.id, "Plot A", 7.5, "loam"
    )
    text = tools.farm_summary_text(session)
    assert "Green Valley (Punjab): 1 field, 7.5 ha in total" in text
    assert "Plot A: 7.5 ha, soil loam" in text


def test_server_offers_the_summary_resource_and_the_prompt():
    resources = [str(r.uri) for r in asyncio.run(mcp.list_resources())]
    prompts = {p.name: p for p in asyncio.run(mcp.list_prompts())}
    assert "agriflow://farms/summary" in resources
    assert "morning_review" in prompts
    text = asyncio.run(mcp.get_prompt("morning_review")).messages[0].content.text
    assert "get_farm_weather" in text and "soil_moisture_summary" in text
