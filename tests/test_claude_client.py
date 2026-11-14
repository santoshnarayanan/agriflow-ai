"""Unit tests that never call the network (CCA: test without spending credits)."""

from agriflow.claude.client import estimate_cost_usd
from agriflow.claude.mock import mock_message


def test_haiku_cost_estimate():
    # 1M input + 1M output on Haiku 5.5 = $0.10 + $0.50
    assert round(estimate_cost_usd("claude-haiku-5-5", 1_000_000, 1_000_000), 2) == 0.60


def test_unknown_model_costs_zero_instead_of_crashing():
    assert estimate_cost_usd("unknown-model", 100, 100) == 0.0


def test_mock_message_shape():
    msg = mock_message("hi")
    assert msg.content[0].text == "hi"
    assert msg.stop_reason == "end_turn"
