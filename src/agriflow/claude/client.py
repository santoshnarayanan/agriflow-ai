"""The only place that talks to Anthropic.

CCA topics: model selection, cost control (max_tokens, usage logging),
mock mode for tests, and a single client instance.
"""

from __future__ import annotations

import logging
from functools import lru_cache

from anthropic import Anthropic

from agriflow.config import settings

log = logging.getLogger("agriflow.claude")

# USD per 1M tokens (Anthropic first-party list prices). Check the pricing page if these change.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


@lru_cache
def get_client() -> Anthropic:
    # Reads ANTHROPIC_API_KEY from the environment / .env. Never log the key.
    return Anthropic(api_key=settings.anthropic_api_key or None)


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = PRICES.get(model, (0.0, 0.0))
    return (input_tokens * in_price + output_tokens * out_price) / 1_000_000


def log_usage(model: str, input_tokens: int, output_tokens: int) -> None:
    cost = estimate_cost_usd(model, input_tokens, output_tokens)
    log.info(
        "model=%s in=%d out=%d est_cost_usd=%.6f",
        model,
        input_tokens,
        output_tokens,
        cost,
    )
