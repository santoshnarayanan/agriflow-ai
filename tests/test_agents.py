"""Phase 6 tests: structured output, tool validation and the bounded tool loop.

Mock mode is on, and the loop is driven by scripted replies, so nothing calls Claude.
"""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from agriflow.agents import farm_agent as farm_agent_module
from agriflow.agents.farm_agent import FarmAgent
from agriflow.agents.schemas import FieldRecommendation
from agriflow.agents.tools import TOOL_DEFINITIONS, ToolExecutor
from agriflow.config import settings
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.crop_service import CropService
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", True)


@pytest.fixture()
def services(session):
    farm_repo = FarmRepository(session)
    field_repo = FieldRepository(session)
    crop_repo = CropRepository(session)
    return (
        FarmService(farm_repo),
        FieldService(farm_repo, field_repo),
        CropService(field_repo, crop_repo),
    )


def _text(text):
    return SimpleNamespace(type="text", text=text)


def _tool_use(name, tool_input, block_id="tool_1"):
    return SimpleNamespace(type="tool_use", id=block_id, name=name, input=tool_input)


def _reply(stop_reason, *blocks):
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks))


# --- Tool definitions ---------------------------------------------------

def test_every_tool_is_strict_and_closed():
    for tool in TOOL_DEFINITIONS:
        assert tool["strict"] is True
        assert tool["input_schema"]["additionalProperties"] is False
        assert tool["description"]


# --- Tool executor: validation -----------------------------------------

def test_unknown_tool_is_an_error_result(services):
    executor = ToolExecutor(*services)
    output, is_error = executor.run("delete_everything", {})
    assert is_error is True
    assert "Unknown tool" in output


def test_extra_input_is_rejected_not_executed(services):
    executor = ToolExecutor(*services)
    _, is_error = executor.run("get_farm", {"farm_id": str(uuid4()), "drop": "table"})
    assert is_error is True


def test_bad_uuid_is_rejected(services):
    executor = ToolExecutor(*services)
    _, is_error = executor.run("get_farm", {"farm_id": "not-a-uuid"})
    assert is_error is True


def test_missing_farm_is_an_error_result(services):
    executor = ToolExecutor(*services)
    output, is_error = executor.run("get_farm", {"farm_id": str(uuid4())})
    assert is_error is True
    assert "not found" in output


def test_list_tools_return_real_data(services):
    farm_service, field_service, _ = services
    farm = farm_service.create("Green Valley")
    field_service.create(farm.id, "Plot A", area_ha=3.0)
    executor = ToolExecutor(*services)

    output, is_error = executor.run("list_fields", {"farm_id": str(farm.id)})
    assert is_error is False
    assert "Plot A" in output


# --- Agent loop ---------------------------------------------------------

def test_loop_runs_tool_then_answers(services, monkeypatch):
    calls = []
    replies = iter(
        [
            _reply("tool_use", _tool_use("list_farms", {})),
            _reply("end_turn", _text("You have one farm.")),
        ]
    )

    def scripted(system, messages, tools=None, model=None):
        calls.append(list(messages))
        return next(replies)

    monkeypatch.setattr(farm_agent_module, "create_message", scripted)
    answer = FarmAgent(ToolExecutor(*services)).answer("How many farms?")

    assert answer.text == "You have one farm."
    assert answer.tools_used == ["list_farms"]
    assert answer.stop_reason == "end_turn"
    # The second call must include the tool result that was sent back to Claude.
    last_user = calls[1][-1]
    assert last_user["role"] == "user"
    assert last_user["content"][0]["type"] == "tool_result"
    assert last_user["content"][0]["tool_use_id"] == "tool_1"


def test_loop_stops_at_the_tool_round_limit(services, monkeypatch):
    attempts = []

    def always_tool(system, messages, tools=None, model=None):
        attempts.append(1)
        return _reply("tool_use", _tool_use("list_farms", {}, block_id=f"t{len(attempts)}"))

    monkeypatch.setattr(farm_agent_module, "create_message", always_tool)
    answer = FarmAgent(ToolExecutor(*services)).answer("loop forever")

    assert answer.stop_reason == "tool_limit"
    assert len(attempts) == settings.max_tool_rounds + 1


def test_refusal_is_returned_safely(services, monkeypatch):
    monkeypatch.setattr(
        farm_agent_module, "create_message", lambda *a, **k: _reply("refusal")
    )
    answer = FarmAgent(ToolExecutor(*services)).answer("something")
    assert answer.stop_reason == "refusal"
    assert answer.text


def test_agent_endpoint_in_mock_mode(client):
    response = client.post("/agent/ask", json={"question": "Any farms?"})
    assert response.status_code == 200
    body = response.json()
    assert body["stop_reason"] == "end_turn"
    assert body["tools_used"] == []


def test_agent_endpoint_rejects_empty_question(client):
    response = client.post("/agent/ask", json={"question": ""})
    assert response.status_code == 422


# --- Structured recommendation -----------------------------------------

def test_recommendation_endpoint_returns_validated_structure(client):
    farm = client.post("/farms", json={"name": "Farm"}).json()
    field = client.post(
        f"/farms/{farm['id']}/fields", json={"name": "Plot A", "area_ha": 2.0}
    ).json()

    response = client.post(f"/fields/{field['id']}/recommendation")
    assert response.status_code == 200
    body = response.json()
    assert body["urgency"] in {"low", "medium", "high"}
    assert body["confidence"] in {"low", "medium", "high"}
    assert isinstance(body["actions"], list)
    FieldRecommendation.model_validate(body)


def test_recommendation_for_missing_field_returns_404(client):
    response = client.post(f"/fields/{uuid4()}/recommendation")
    assert response.status_code == 404


# --- Incomplete structured replies --------------------------------------

def test_cut_off_structured_reply_raises_a_clear_error(monkeypatch):
    from agriflow.claude import client as claude_client

    monkeypatch.setattr(settings, "mock_claude", False)

    class FakeMessages:
        def parse(self, **kwargs):
            # Claude stopped at the token limit, so the JSON is incomplete.
            return SimpleNamespace(
                stop_reason="max_tokens",
                parsed_output=None,
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    with pytest.raises(claude_client.ModelReplyError):
        claude_client.parse_structured("sys", [{"role": "user", "content": "x"}], FieldRecommendation)


def test_structured_calls_use_the_larger_token_limit(monkeypatch):
    from agriflow.claude import client as claude_client

    monkeypatch.setattr(settings, "mock_claude", False)
    sent = {}

    class FakeMessages:
        def parse(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                stop_reason="end_turn",
                parsed_output=FieldRecommendation(
                    summary="s", urgency="low", actions=[], confidence="low", data_gaps=[]
                ),
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    claude_client.parse_structured("sys", [{"role": "user", "content": "x"}], FieldRecommendation)
    assert sent["max_tokens"] == settings.max_structured_tokens
    assert sent["max_tokens"] > settings.max_output_tokens


def test_cut_off_reply_returns_502_not_500(client, monkeypatch):
    from agriflow.claude import client as claude_client

    farm = client.post("/farms", json={"name": "Farm"}).json()
    field = client.post(f"/farms/{farm['id']}/fields", json={"name": "Plot", "area_ha": 1.0}).json()

    def cut_off(*args, **kwargs):
        raise claude_client.ModelReplyError("The assistant's reply was cut short. Please try again.")

    monkeypatch.setattr("agriflow.services.recommendation_service.parse_structured", cut_off)
    monkeypatch.setattr(settings, "mock_claude", False)
    response = client.post(f"/fields/{field['id']}/recommendation")
    assert response.status_code == 502
    assert "cut short" in response.json()["detail"]
