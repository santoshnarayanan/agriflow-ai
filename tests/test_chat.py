"""Chat tests. Mock mode is forced on, so no Claude credits are spent.

CCA topics: testing non-deterministic AI features with a mock, validating input at the
edge, context trimming, and failing safely.
"""

from uuid import uuid4

import anthropic
import httpx
import pytest

from agriflow.claude import client as claude_client
from agriflow.claude.mock import MOCK_REPLY
from agriflow.config import settings
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.chat_service import MAX_HISTORY_TURNS, ChatService
from agriflow.services.crop_service import CropService
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", True)


def _user(text: str) -> dict:
    return {"role": "user", "content": text}


def test_stream_returns_mock_reply(client):
    response = client.post(
        "/chat/stream", json={"messages": [_user("Is my soil dry?")]}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert MOCK_REPLY.split()[0] in response.text


def test_farm_context_lists_fields_and_crops(session):
    farm_repo = FarmRepository(session)
    farms = FarmService(farm_repo)
    fields = FieldService(farm_repo, FieldRepository(session))
    crops = CropService(FieldRepository(session), CropRepository(session))
    chat = ChatService(farms, fields, crops)

    farm = farms.create("Green Valley", region="Punjab")
    field = fields.create(farm.id, "Plot A", area_ha=12.5, soil_type="loam")
    crops.plant(field.id, "Wheat", variety="HD-2967")

    system, _ = chat.prepare(farm.id, [_user("Summarise my farm")])

    assert "Green Valley" in system
    assert "Plot A" in system
    assert "Wheat" in system


def test_unknown_farm_returns_404(client):
    response = client.post(
        "/chat/stream", json={"farm_id": str(uuid4()), "messages": [_user("Hi")]}
    )
    assert response.status_code == 404


def test_conversation_must_end_with_user_message(client):
    response = client.post(
        "/chat/stream",
        json={"messages": [_user("Hi"), {"role": "assistant", "content": "Hello"}]},
    )
    assert response.status_code == 422


def test_empty_message_is_rejected(client):
    response = client.post("/chat/stream", json={"messages": [_user("")]})
    assert response.status_code == 422


def test_message_longer_than_limit_is_rejected(client):
    response = client.post("/chat/stream", json={"messages": [_user("x" * 4001)]})
    assert response.status_code == 422


def test_too_many_messages_are_rejected(client):
    messages = [_user("hi") if i % 2 == 0 else {"role": "assistant", "content": "ok"}
                for i in range(21)]
    messages[-1] = _user("last")
    response = client.post("/chat/stream", json={"messages": messages})
    assert response.status_code == 422


def test_unknown_fields_are_rejected(client):
    response = client.post(
        "/chat/stream", json={"messages": [_user("Hi")], "temperature": 1}
    )
    assert response.status_code == 422


def test_history_is_trimmed_and_opens_with_user():
    class Stub:
        def get(self, _):
            return type("F", (), {"name": "Farm", "region": None})()

        def list_for_farm(self, _):
            return []

        def list_for_field(self, _):
            return []

    service = ChatService(Stub(), Stub(), Stub())
    long = []
    for i in range(MAX_HISTORY_TURNS + 5):
        long.append(_user(f"q{i}"))
        long.append({"role": "assistant", "content": f"a{i}"})
    long.append(_user("latest"))

    _, history = service.prepare(None, long)

    assert len(history) <= MAX_HISTORY_TURNS
    assert history[0]["role"] == "user"
    assert history[-1]["content"] == "latest"


def test_stream_reply_shows_safe_message_when_claude_unreachable(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", False)

    class BrokenClient:
        class messages:
            @staticmethod
            def stream(**_):
                raise anthropic.APIConnectionError(
                    request=httpx.Request("POST", "https://api.anthropic.com/v1/messages")
                )

    monkeypatch.setattr(claude_client, "get_client", lambda: BrokenClient())
    pieces = list(claude_client.stream_reply("system", [_user("Hi")]))
    assert claude_client.UNAVAILABLE_MESSAGE in pieces
