"""Prompt caching: the repeated parts of a request are marked for caching, and the cost
of cached reads and writes is estimated correctly. None of these call Claude."""

from types import SimpleNamespace

import pytest

from agriflow.claude import client as claude_client
from agriflow.claude.client import (
    CACHE_READ_MULTIPLIER,
    CACHE_WRITE_MULTIPLIER,
    cached_text,
    capture_usage,
    estimate_cost_usd,
    log_usage,
)
from agriflow.config import settings

MODEL = "claude-haiku-5-5"
TOOLS = [{"name": "list_farms", "description": "x", "strict": True, "input_schema": {}}]


@pytest.fixture(autouse=True)
def live_mode(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", False)


def test_cached_text_marks_the_block_for_caching():
    block = cached_text("rules")[0]
    assert block["cache_control"] == {"type": "ephemeral"}
    assert block["text"] == "rules"


def test_tool_loop_sends_cached_instructions(monkeypatch):
    sent = {}

    class FakeMessages:
        def create(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                content=[], stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1, output_tokens=1)
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    claude_client.create_message("instructions", [{"role": "user", "content": "hi"}], tools=TOOLS)
    assert sent["system"][0]["cache_control"] == {"type": "ephemeral"}


def test_soil_report_document_is_marked_for_caching(monkeypatch):
    sent = {}

    class FakeMessages:
        def create(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                content=[], stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1, output_tokens=1)
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    claude_client.ask_with_document("sys", "q", b"%PDF-1.4 x", "report.pdf")
    document = sent["messages"][0]["content"][0]
    assert document["cache_control"] == {"type": "ephemeral"}


def test_cached_reads_cost_a_tenth_and_writes_cost_more():
    base = estimate_cost_usd(MODEL, 1_000_000, 0)
    assert estimate_cost_usd(MODEL, 0, 0, cache_read_tokens=1_000_000) == pytest.approx(base * CACHE_READ_MULTIPLIER)
    assert estimate_cost_usd(MODEL, 0, 0, cache_write_tokens=1_000_000) == pytest.approx(base * CACHE_WRITE_MULTIPLIER)


def test_capture_records_cache_tokens_per_call():
    usage = SimpleNamespace(
        input_tokens=100, output_tokens=10, cache_read_input_tokens=900, cache_creation_input_tokens=0
    )
    with capture_usage() as records:
        log_usage(MODEL, usage)
    assert records[0]["cache_read_tokens"] == 900
    assert records[0]["input_tokens"] == 100
    assert records[0]["cost_usd"] > 0


def test_batch_discount_halves_the_logged_cost():
    from agriflow.claude.client import BATCH_DISCOUNT

    usage = SimpleNamespace(input_tokens=1000, output_tokens=200, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    with capture_usage() as normal:
        log_usage(MODEL, usage)
    with capture_usage() as batched:
        log_usage(MODEL, usage, discount=BATCH_DISCOUNT)
    assert batched[0]["cost_usd"] == pytest.approx(normal[0]["cost_usd"] * 0.5)
