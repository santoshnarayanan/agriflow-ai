"""Nightly batch: request shape, and how results are saved or recorded as errors.
Batch calls are replaced by fakes, so nothing is sent to Claude."""

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from agriflow.agents.schemas import FieldRecommendation
from agriflow.batch import recommendations as batch
from agriflow.config import settings


class _FakeService:
    def system_prompt(self):
        return "rules"

    def field_context(self, field_id):
        return f"Field {field_id}: 3 ha"


@pytest.fixture()
def isolated_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(batch, "LAST_BATCH_FILE", tmp_path / "runs" / "last_batch.json")
    return tmp_path


def test_each_field_becomes_one_request_with_the_structured_format():
    field_id = uuid4()
    [request] = batch.build_requests(_FakeService(), [field_id])
    assert request["custom_id"] == str(field_id)
    params = request["params"]
    assert params["thinking"] == {"type": "disabled"}
    assert params["max_tokens"] == settings.max_structured_tokens
    assert params["output_config"]["format"]["type"] == "json_schema"
    schema = params["output_config"]["format"]["schema"]
    assert "urgency" in schema["properties"]
    assert schema["additionalProperties"] is False


def test_collect_saves_valid_results_and_records_bad_ones(isolated_runs, monkeypatch):
    good_id, bad_id = uuid4(), uuid4()
    batch.LAST_BATCH_FILE.parent.mkdir(parents=True)
    batch.LAST_BATCH_FILE.write_text(json.dumps({"batch_id": "b1", "field_ids": []}), encoding="utf-8")

    good_text = FieldRecommendation(
        summary="s", urgency="low", actions=[], confidence="low", data_gaps=[]
    ).model_dump_json()
    results = [
        SimpleNamespace(
            custom_id=str(good_id),
            result=SimpleNamespace(
                type="succeeded",
                message=SimpleNamespace(
                    content=[SimpleNamespace(type="text", text=good_text)],
                    usage=SimpleNamespace(input_tokens=1, output_tokens=1),
                ),
            ),
        ),
        SimpleNamespace(
            custom_id=str(bad_id),
            result=SimpleNamespace(
                type="succeeded",
                message=SimpleNamespace(
                    content=[SimpleNamespace(type="text", text="not json")],
                    usage=SimpleNamespace(input_tokens=1, output_tokens=1),
                ),
            ),
        ),
    ]
    monkeypatch.setattr(batch, "batch_status", lambda _id: "ended")
    monkeypatch.setattr(batch, "batch_results", lambda _id: results)

    summary = batch.collect()

    assert summary["saved"] == 1
    assert [e["field_id"] for e in summary["errors"]] == [str(bad_id)]
    assert (batch.RUNS_DIR / "b1" / f"{good_id}.json").exists()
    assert not (batch.RUNS_DIR / "b1" / f"{bad_id}.json").exists()


def test_collect_saves_usage_and_batch_price_cost(isolated_runs, monkeypatch):
    field_id = uuid4()
    batch.LAST_BATCH_FILE.parent.mkdir(parents=True)
    batch.LAST_BATCH_FILE.write_text(json.dumps({"batch_id": "b2", "field_ids": []}), encoding="utf-8")

    text = FieldRecommendation(
        summary="s", urgency="low", actions=[], confidence="low", data_gaps=[]
    ).model_dump_json()
    usage = SimpleNamespace(input_tokens=1000, output_tokens=100)
    results = [
        SimpleNamespace(
            custom_id=str(field_id),
            result=SimpleNamespace(
                type="succeeded",
                message=SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], usage=usage),
            ),
        )
    ]
    monkeypatch.setattr(batch, "batch_status", lambda _id: "ended")
    monkeypatch.setattr(batch, "batch_results", lambda _id: results)
    monkeypatch.setattr(batch.settings, "model", "claude-haiku-5-5")

    summary = batch.collect()

    # Haiku 5.5: $0.10 in and $0.50 out per 1M tokens, at half price for batches.
    expected = 0.5 * (1000 * 0.10 + 100 * 0.50) / 1_000_000
    assert summary["total_cost_usd"] == round(expected, 6)
    saved = json.loads((batch.RUNS_DIR / "b2" / "usage.json").read_text(encoding="utf-8"))
    assert saved["requests"][0]["field_id"] == str(field_id)
    assert saved["requests"][0]["input_tokens"] == 1000
    assert saved["total_cost_usd"] == round(expected, 6)


def test_collect_reports_progress_while_the_batch_is_running(isolated_runs, monkeypatch):
    batch.LAST_BATCH_FILE.parent.mkdir(parents=True)
    batch.LAST_BATCH_FILE.write_text(json.dumps({"batch_id": "b2", "field_ids": []}), encoding="utf-8")
    monkeypatch.setattr(batch, "batch_status", lambda _id: "in_progress")
    summary = batch.collect()
    assert summary["status"] == "in_progress"
    assert summary["saved"] == 0


def test_collect_before_any_submit_is_a_clear_error(isolated_runs):
    with pytest.raises(FileNotFoundError, match="No batch has been submitted"):
        batch.collect()
