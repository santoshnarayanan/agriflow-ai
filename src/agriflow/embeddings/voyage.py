"""Embedding client for Voyage AI, with an offline mock for tests.

CCA and RAG topics: documents and queries are embedded with different input types, and the
same model must be used for both, or the similarity scores mean nothing.
"""

import hashlib
import math
import random
import time
from functools import lru_cache

import voyageai

from agriflow.config import settings

BATCH_SIZE = 32
# Voyage can refuse a request even when we pace them. Retry once after the pause, then give up.
RATE_LIMIT_RETRIES = 2

_last_request_at: float | None = None


def _respect_rate_limit() -> None:
    """Wait so that Voyage requests are at least the configured interval apart."""
    global _last_request_at
    if _last_request_at is not None:
        wait = settings.voyage_min_interval_seconds - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
    _last_request_at = time.monotonic()


def _embed_with_retry(texts: list[str], input_type: str) -> list[list[float]]:
    """Call Voyage, and when it reports a rate limit, wait one interval and try again."""
    for attempt in range(RATE_LIMIT_RETRIES + 1):
        _respect_rate_limit()
        try:
            result = _client().embed(texts, model=settings.embedding_model, input_type=input_type)
            return result.embeddings
        except voyageai.error.RateLimitError:
            if attempt == RATE_LIMIT_RETRIES:
                raise
            time.sleep(settings.voyage_min_interval_seconds)
    raise RuntimeError("unreachable")


@lru_cache
def _client() -> voyageai.Client:
    # The key is read from the environment, never logged.
    return voyageai.Client(api_key=settings.voyage_api_key)


def _mock_vector(text: str) -> list[float]:
    """Same text gives the same vector, so an exact match always scores 1.0 in tests."""
    seed = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")
    rng = random.Random(seed)
    values = [rng.uniform(-1.0, 1.0) for _ in range(settings.embedding_dimensions)]
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embed passages from documents that will be searched."""
    if settings.mock_claude:
        return [_mock_vector(t) for t in texts]
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        vectors.extend(_embed_with_retry(batch, "document"))
    return vectors


def embed_query(text: str) -> list[float]:
    """Embed a question. Queries use a different input type from documents."""
    if settings.mock_claude:
        return _mock_vector(text)
    return _embed_with_retry([text], "query")[0]
