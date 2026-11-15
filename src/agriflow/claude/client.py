"""The only place that talks to Anthropic.

CCA topics: model selection, cost control (max_tokens, usage logging),
mock mode for tests, and a single client instance.
"""

from __future__ import annotations

import base64
import logging
from collections.abc import Iterable, Iterator
from functools import lru_cache
from typing import Any, TypeVar

from anthropic import Anthropic, APIConnectionError, APIStatusError
from pydantic import BaseModel

from agriflow.claude.mock import MOCK_REPLY
from agriflow.config import settings

log = logging.getLogger("agriflow.claude")

ModelT = TypeVar("ModelT", bound=BaseModel)


class ModelReplyError(Exception):
    """Claude's reply was unusable (cut off or in the wrong shape). Safe to show the user."""

UNAVAILABLE_MESSAGE = "\n\n[The assistant is unavailable right now. Please try again shortly.]"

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


def stream_reply(system: str, messages: list[dict], model: str | None = None) -> Iterator[str]:
    """Yield the assistant's reply as text pieces while Claude writes it.

    CCA topics: streaming, max_tokens cap, usage logging, and a friendly error
    instead of a stack trace when the API is unavailable.
    """
    model = model or settings.model

    if settings.mock_claude:
        for word in MOCK_REPLY.split(" "):
            yield word + " "
        log_usage(model, 0, 0)
        return

    try:
        with get_client().messages.stream(
            model=model,
            max_tokens=settings.max_output_tokens,
            system=system,
            messages=messages,
        ) as stream:
            yield from stream.text_stream
            final = stream.get_final_message()
        log_usage(model, final.usage.input_tokens, final.usage.output_tokens)
    except (APIConnectionError, APIStatusError) as exc:
        # Log the detail server-side; show the user only a safe message.
        log.warning("Claude call failed: %s", type(exc).__name__)
        yield UNAVAILABLE_MESSAGE


def parse_structured(
    system: str, messages: list[dict], output_format: type[ModelT], model: str | None = None
) -> ModelT:
    """Ask Claude for JSON that matches a Pydantic model (structured outputs).

    CCA topics: structured output, schema validation, and failing loudly on bad data.
    Raises a typed API error if the request fails; the caller decides what to show.
    """
    model = model or settings.model
    if settings.mock_claude:
        from agriflow.claude.mock import mock_structured

        log_usage(model, 0, 0)
        return mock_structured(output_format)

    response = get_client().messages.parse(
        model=model,
        max_tokens=settings.max_structured_tokens,
        system=system,
        messages=messages,
        output_format=output_format,
    )
    log_usage(model, response.usage.input_tokens, response.usage.output_tokens)
    if response.stop_reason == "max_tokens":
        # A cut-off JSON reply cannot be trusted, so fail clearly instead of guessing.
        raise ModelReplyError("The assistant's reply was cut short. Please try again.")
    if response.parsed_output is None:
        raise ModelReplyError("The assistant's reply did not match the expected structure.")
    return response.parsed_output


def create_message(
    system: str,
    messages: list[dict],
    tools: list[dict[str, Any]] | None = None,
    model: str | None = None,
) -> Any:
    """One non-streaming Messages call, used by the tool-use loop."""
    model = model or settings.model
    if settings.mock_claude:
        from agriflow.claude.mock import mock_message

        log_usage(model, 0, 0)
        return mock_message(MOCK_REPLY)

    # Thinking is off and effort is low: hidden reasoning used the output budget and cut
    # answers short. Tool decisions are simple enough for low effort.
    kwargs: dict[str, Any] = {
        "model": model,
        "max_tokens": settings.max_agent_tokens,
        "thinking": {"type": "disabled"},
        "output_config": {"effort": "low"},
        "system": system,
        "messages": messages,
    }
    if tools:
        kwargs["tools"] = tools
    response = get_client().messages.create(**kwargs)
    log_usage(model, response.usage.input_tokens, response.usage.output_tokens)
    return response


def text_of(blocks: Iterable[Any]) -> str:
    return "".join(b.text for b in blocks if getattr(b, "type", None) == "text")


def ask_with_document(
    system: str, question: str, pdf_bytes: bytes, title: str, model: str | None = None
) -> tuple[str, list[dict]]:
    """Answer a question about a PDF, with page citations (Claude's citations feature).

    The document is treated as data: the system prompt tells Claude to ignore any
    instructions written inside it.
    """
    model = model or settings.model
    if settings.mock_claude:
        from agriflow.claude.mock import MOCK_DOCUMENT_ANSWER, MOCK_DOCUMENT_CITATIONS

        log_usage(model, 0, 0)
        return MOCK_DOCUMENT_ANSWER, MOCK_DOCUMENT_CITATIONS

    document = {
        "type": "document",
        "source": {
            "type": "base64",
            "media_type": "application/pdf",
            "data": base64.standard_b64encode(pdf_bytes).decode("ascii"),
        },
        "title": title,
        "citations": {"enabled": True},
    }
    # Thinking is off and effort is low: Haiku's hidden reasoning used the whole output
    # budget on long reports, leaving no visible answer.
    response = get_client().messages.create(
        model=model,
        max_tokens=settings.max_document_tokens,
        thinking={"type": "disabled"},
        output_config={"effort": "low"},
        system=system,
        messages=[
            {"role": "user", "content": [document, {"type": "text", "text": question}]}
        ],
    )
    log_usage(model, response.usage.input_tokens, response.usage.output_tokens)
    if response.stop_reason == "max_tokens":
        raise ModelReplyError(
            "The answer was too long for one reply. Ask about one field or section at a time."
        )

    text_parts: list[str] = []
    citations: list[dict] = []
    for block in response.content:
        if getattr(block, "type", None) != "text":
            continue
        text_parts.append(block.text)
        for citation in getattr(block, "citations", None) or []:
            if getattr(citation, "type", None) == "page_location":
                citations.append(
                    {
                        "quote": citation.cited_text,
                        "document": citation.document_title,
                        "page": citation.start_page_number,
                    }
                )
    return "".join(text_parts), citations


MOCK_PASSAGE_ANSWER = "Mock answer: according to the retrieved passages, check soil pH before sowing."


def ask_with_passages(
    system: str, question: str, labelled_passages: list[str], model: str | None = None
) -> str:
    """Answer a question from retrieved passages that the caller has already selected.

    RAG pattern: retrieval chooses the passages, and Claude answers from them. The passages
    are data, so the system prompt tells Claude to ignore any instructions inside them.
    """
    model = model or settings.model
    if settings.mock_claude:
        log_usage(model, 0, 0)
        return MOCK_PASSAGE_ANSWER

    passage_block = "\n\n".join(labelled_passages)
    response = get_client().messages.create(
        model=model,
        max_tokens=settings.max_document_tokens,
        thinking={"type": "disabled"},
        output_config={"effort": "low"},
        system=system,
        messages=[
            {
                "role": "user",
                "content": f"Passages:\n{passage_block}\n\nQuestion: {question}",
            }
        ],
    )
    log_usage(model, response.usage.input_tokens, response.usage.output_tokens)
    if response.stop_reason == "max_tokens":
        raise ModelReplyError("The answer was too long for one reply. Try a narrower question.")
    return text_of(response.content)
