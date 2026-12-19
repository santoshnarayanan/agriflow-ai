"""Nightly field recommendations as one Message Batch.

A batch costs about half the normal price, and it can take up to 24 hours. So the job is two
steps: submit (once a night), then collect (later, after the batch has ended). Answers are saved
in the batch_answers table, one row per field (Phase 9.5). Nothing is written to files: the
batch id is in the table, and collect reads the newest one from there.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from agriflow.agents.schemas import FieldRecommendation
from agriflow.claude.client import (
    BATCH_DISCOUNT,
    batch_results,
    batch_status,
    estimate_cost_usd,
    log_usage,
    submit_batch,
)
from agriflow.config import settings
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.recommendation_service import RecommendationService


def build_requests(system_prompt: str, contexts: dict[UUID, str]) -> list[dict[str, Any]]:
    """One Messages request per field. custom_id is the field id, so results can be matched."""
    schema = FieldRecommendation.model_json_schema()
    # The batch API requires the object to be closed: no fields beyond those declared.
    schema["additionalProperties"] = False
    return [
        {
            "custom_id": str(field_id),
            "params": {
                "model": settings.model,
                "max_tokens": settings.max_structured_tokens,
                "thinking": {"type": "disabled"},
                "output_config": {
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": schema},
                },
                "system": system_prompt,
                "messages": [{"role": "user", "content": context}],
            },
        }
        for field_id, context in contexts.items()
    ]


def submit(service: RecommendationService, answers: BatchAnswerService, field_ids: list[UUID]) -> str:
    """Send the batch, then record one pending row per field with the text sent.

    If the rows cannot be saved after the batch was accepted, the error names the batch id, so
    the batch can still be found in the Console and its results read by hand.
    """
    contexts = {field_id: service.field_context(field_id) for field_id in field_ids}
    submitted_at = datetime.now(UTC)
    batch_id = submit_batch(build_requests(service.system_prompt(), contexts))
    try:
        answers.record_submission(batch_id, submitted_at, settings.model, contexts)
    except Exception as exc:
        raise RuntimeError(
            f"The batch {batch_id} was sent, but its rows could not be saved ({type(exc).__name__}). "
            "Keep this id: it is in the Console Batches page."
        ) from exc
    return batch_id


def collect(answers: BatchAnswerService) -> dict[str, Any]:
    """Read the newest batch and save each answer. Returns a summary, or the status if it has not ended."""
    batch_id = answers.latest_batch_id()
    if batch_id is None:
        raise RuntimeError("No batch has been submitted yet. Run the submit step first.")
    status = batch_status(batch_id)
    if status != "ended":
        return {"batch_id": batch_id, "status": status, "saved": 0, "errors": [], "total_cost_usd": 0.0}
    if not answers.has_pending(batch_id):
        return {"batch_id": batch_id, "status": status, "saved": 0, "errors": [], "total_cost_usd": 0.0,
                "message": "This batch was already collected."}

    saved, errors, total_cost = 0, [], 0.0
    for item in batch_results(batch_id):
        field_id = UUID(item.custom_id)
        result = item.result
        saved_at = datetime.now(UTC)
        if result.type != "succeeded":
            detail = str(getattr(result, "error", ""))[:300]
            reason = f"{result.type}: {detail}"[:300]
            errors.append({"field_id": item.custom_id, "reason": result.type, "detail": detail})
            answers.record_result(batch_id, field_id, recommendation=None, error=reason,
                                  usage=None, saved_at=saved_at)
            continue
        message = result.message
        text = "".join(b.text for b in message.content if getattr(b, "type", None) == "text")
        log_usage(settings.model, message.usage, discount=BATCH_DISCOUNT)
        usage = _usage(message.usage)
        total_cost += usage["cost_usd"]  # every succeeded request is billed, valid or not
        try:
            recommendation = FieldRecommendation.model_validate_json(text)
        except ValueError as exc:  # a reply that does not fit the format is recorded, not saved
            reason = f"did not match the format: {exc}"[:200]
            errors.append({"field_id": item.custom_id, "reason": reason})
            answers.record_result(batch_id, field_id, recommendation=None, error=reason,
                                  usage=usage, saved_at=saved_at)
            continue
        answers.record_result(batch_id, field_id, recommendation=recommendation, error=None,
                              usage=usage, saved_at=saved_at)
        saved += 1

    return {
        "batch_id": batch_id,
        "status": status,
        "saved": saved,
        "errors": errors,
        "total_cost_usd": round(total_cost, 6),
    }


def _usage(usage: Any) -> dict[str, Any]:
    """One request's tokens and batch-price cost. Missing counts count as zero."""
    input_tokens = getattr(usage, "input_tokens", 0) or 0
    output_tokens = getattr(usage, "output_tokens", 0) or 0
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    cost = BATCH_DISCOUNT * estimate_cost_usd(
        settings.model, input_tokens, output_tokens, cache_read, cache_write
    )
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "cost_usd": round(cost, 6),
    }
