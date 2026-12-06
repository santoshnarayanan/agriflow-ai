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
    monkeypatch.setattr(settings, "max_tool_rounds", 5)  # do not depend on a local .env value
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


# --- Knowledge search tool (Phase 8) ------------------------------------

class _FakeKnowledge:
    def __init__(self, hits):
        self._hits = hits

    def search(self, question, limit=4):
        return self._hits


def test_search_knowledge_returns_passages_with_document_and_page(services):
    from uuid import uuid4

    from agriflow.domain.knowledge import SearchHit

    hit = SearchHit(
        id=uuid4(), document_title="Kentucky wheat guide", page=3,
        text="Apply lime when soil pH is low.", similarity=0.82,
    )
    executor = ToolExecutor(*services, knowledge=_FakeKnowledge([hit]))
    output, is_error = executor.run("search_knowledge", {"question": "When to apply lime?"})

    assert is_error is False
    assert "Kentucky wheat guide" in output
    assert '"page": 3' in output


def test_search_knowledge_with_no_match_is_not_an_error(services):
    executor = ToolExecutor(*services, knowledge=_FakeKnowledge([]))
    output, is_error = executor.run("search_knowledge", {"question": "Rainfall forecast?"})

    assert is_error is False
    assert "No relevant passage" in output


def test_search_knowledge_without_a_knowledge_base_is_an_error_result(services):
    executor = ToolExecutor(*services)
    _, is_error = executor.run("search_knowledge", {"question": "Anything?"})
    assert is_error is True


def test_search_knowledge_rejects_extra_input(services):
    executor = ToolExecutor(*services, knowledge=_FakeKnowledge([]))
    _, is_error = executor.run("search_knowledge", {"question": "x", "limit": 100})
    assert is_error is True


def test_assistant_calls_turn_thinking_off_and_use_the_agent_limit(monkeypatch):
    from agriflow.claude import client as claude_client

    monkeypatch.setattr(settings, "mock_claude", False)
    sent = {}

    class FakeMessages:
        def create(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text="ok")],
                stop_reason="end_turn",
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    claude_client.create_message("sys", [{"role": "user", "content": "hi"}], tools=TOOL_DEFINITIONS)

    assert sent["thinking"] == {"type": "disabled"}
    assert sent["output_config"] == {"effort": "low"}
    assert sent["max_tokens"] == settings.max_agent_tokens


# --- The tool-round limit applies per question (simulated, no credits) ---------

def test_tool_round_limit_resets_for_each_question(services, monkeypatch):
    monkeypatch.setattr(settings, "max_tool_rounds", 5)

    tool_round = _reply("tool_use", _tool_use("list_farms", {}))
    answer = _reply("end_turn", _text("Here is the answer."))

    replies = []
    for _ in range(5):                 # questions 1 to 5: one tool round, then an answer
        replies += [tool_round, answer]
    replies += [tool_round] * (settings.max_tool_rounds + 1)  # question 6: never stops asking for tools
    replies += [answer]                # question 7: a normal answer again

    remaining = iter(replies)
    monkeypatch.setattr(farm_agent_module, "create_message", lambda *a, **k: next(remaining))

    agent = FarmAgent(ToolExecutor(*services))
    stop_reasons = [agent.answer(f"question {n}").stop_reason for n in range(1, 8)]

    assert stop_reasons == ["end_turn"] * 5 + ["tool_limit", "end_turn"]


# --- The search tool is offered only when there is something to search ---------

class _EmptyKnowledge(_FakeKnowledge):
    def has_documents(self):
        return False


class _FilledKnowledge(_FakeKnowledge):
    def has_documents(self):
        return True


def test_search_tool_is_left_out_when_knowledge_base_is_empty(services):
    executor = ToolExecutor(*services, knowledge=_EmptyKnowledge([]))
    names = [t["name"] for t in executor.definitions()]
    assert "search_knowledge" not in names
    assert "list_farms" in names


def test_search_tool_is_offered_when_documents_exist(services):
    executor = ToolExecutor(*services, knowledge=_FilledKnowledge([]))
    assert "search_knowledge" in [t["name"] for t in executor.definitions()]


def test_search_tool_is_left_out_without_a_knowledge_service(services):
    executor = ToolExecutor(*services)
    assert "search_knowledge" not in [t["name"] for t in executor.definitions()]


# --- Code execution server tool (Phase 10) -------------------------------

def _server_tool_use(name: str):
    return SimpleNamespace(type="server_tool_use", name=name, id="srv_1", input={})


def test_code_execution_is_offered_only_when_enabled(services, monkeypatch):
    seen = []

    def scripted(system, messages, tools=None, model=None):
        seen.append(tools)
        return _reply("end_turn", _text("ok"))

    monkeypatch.setattr(farm_agent_module, "create_message", scripted)
    monkeypatch.setattr(settings, "code_execution_enabled", False)
    FarmAgent(ToolExecutor(*services)).answer("mean soil moisture?")
    assert all(t.get("type") != "code_execution_20260521" for t in seen[-1])

    monkeypatch.setattr(settings, "code_execution_enabled", True)
    FarmAgent(ToolExecutor(*services)).answer("mean soil moisture?")
    assert {"type": "code_execution_20260521", "name": "code_execution"} in seen[-1]


def test_pause_turn_continues_and_records_the_server_tool(services, monkeypatch):
    monkeypatch.setattr(settings, "max_tool_rounds", 5)
    monkeypatch.setattr(settings, "code_execution_enabled", True)
    replies = iter(
        [
            _reply("pause_turn", _server_tool_use("code_execution")),
            _reply("end_turn", _text("The mean is 24.1%.")),
        ]
    )
    sent = []

    def scripted(system, messages, tools=None, model=None):
        sent.append(list(messages))
        return next(replies)

    monkeypatch.setattr(farm_agent_module, "create_message", scripted)
    answer = FarmAgent(ToolExecutor(*services)).answer("mean soil moisture?")
    assert answer.text == "The mean is 24.1%."
    assert answer.tools_used == ["code_execution"]
    # The paused turn is sent back unchanged, so Claude can continue it.
    assert sent[1][-1]["role"] == "assistant"
