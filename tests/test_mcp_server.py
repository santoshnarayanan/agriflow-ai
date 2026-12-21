"""MCP server (Phase 11): the read-only tools, run against the Podman test database.

No Claude calls. The server is checked by listing its tools and their annotations, which is
what a client does first."""

import asyncio
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from agriflow.agents.schemas import FieldRecommendation
from agriflow.mcp_server import tools
from agriflow.mcp_server.server import mcp
from agriflow.repositories.batch_answer_repository import BatchAnswerRepository
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.crop_service import CropService
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService
from agriflow.services.recommendation_service import RecommendationService


def _setup(session: Session):
    farm = FarmService(FarmRepository(session)).create("Green Valley", "Punjab")
    fields = FieldService(FarmRepository(session), FieldRepository(session))
    field = fields.create(farm.id, "Plot A", 7.5, "loam")
    crops = CropService(FieldRepository(session), CropRepository(session))
    crops.plant(field.id, "Wheat", "HD-2967", sown_on=date(2026, 11, 10))
    return farm, field


def test_list_farms_and_fields(session: Session):
    farm, _ = _setup(session)
    farms = tools.list_farms(session)
    assert [f["name"] for f in farms] == ["Green Valley"]
    fields = tools.list_fields(session, farm.id)
    assert [f["name"] for f in fields] == ["Plot A"]
    assert fields[0]["area_ha"] == 7.5


def test_get_field_includes_its_crops(session: Session):
    _, field = _setup(session)
    result = tools.get_field(session, field.id)
    assert result["name"] == "Plot A"
    assert result["crops"][0]["name"] == "Wheat"
    assert result["crops"][0]["sown_on"] == "2026-11-10"


def test_missing_records_give_a_clear_message(session: Session):
    with pytest.raises(ValueError, match="not found|does not exist|No "):
        tools.get_field(session, uuid4())
    with pytest.raises(ValueError):
        tools.list_fields(session, uuid4())


def test_batch_answer_is_none_until_one_is_saved_then_stale_after_a_change(session: Session):
    _, field = _setup(session)
    assert tools.get_batch_answer(session, field.id) is None

    recommendations = RecommendationService(
        FieldService(FarmRepository(session), FieldRepository(session)),
        CropService(FieldRepository(session), CropRepository(session)),
    )
    answers = BatchAnswerService(BatchAnswerRepository(session), recommendations)
    context = recommendations.field_context(field.id)
    answers.record_submission("b-mcp", datetime.now(UTC), "claude-haiku-5-5", {field.id: context})
    answers.record_result(
        "b-mcp",
        field.id,
        recommendation=FieldRecommendation(
            summary="Monitor emergence.", urgency="low", actions=[], confidence="low", data_gaps=[]
        ),
        error=None,
        usage=None,
        saved_at=datetime.now(UTC),
    )

    saved = tools.get_batch_answer(session, field.id)
    assert saved["summary"] == "Monitor emergence."
    assert saved["stale"] is False

    fields = FieldService(FarmRepository(session), FieldRepository(session))
    fields.update(field.id, "Plot A", 9.0, "loam")
    assert tools.get_batch_answer(session, field.id)["stale"] is True


def test_server_lists_its_read_only_tools():
    listed = asyncio.run(mcp.list_tools())
    names = sorted(t.name for t in listed)
    assert names == [
        "get_batch_answer",
        "get_farm_weather",
        "get_field",
        "get_weather_forecast",
        "irrigation_summary",
        "list_farms",
        "list_fields",
        "soil_moisture_summary",
    ]
    for tool in listed:
        assert tool.annotations is not None
        assert tool.annotations.readOnlyHint is True
        assert tool.annotations.destructiveHint is False
