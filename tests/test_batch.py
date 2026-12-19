"""Nightly batch: request shape, submit recording, and collect saving answers to batch_answers.

Batch calls are replaced by fakes, so nothing is sent to Claude. Database tests run against the
Podman test database (agriflow_test)."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from agriflow.agents.schemas import FieldRecommendation
from agriflow.batch import recommendations as batch
from agriflow.config import settings
from agriflow.db.models import BatchAnswerRow, FarmRow, FieldRow
from agriflow.repositories.batch_answer_repository import BatchAnswerRepository
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.crop_service import CropService
from agriflow.services.field_service import FieldService
from agriflow.services.recommendation_service import RecommendationService


@pytest.fixture()
def isolated_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(batch, "LAST_BATCH_FILE", tmp_path / "runs" / "last_batch.json")
    return tmp_path


def _recommendations(session: Session) -> RecommendationService:
    fields = FieldService(FarmRepository(session), FieldRepository(session))
    crops = CropService(FieldRepository(session), CropRepository(session))
    return RecommendationService(fields, crops)


def _service(session: Session) -> BatchAnswerService:
    return BatchAnswerService(BatchAnswerRepository(session), _recommendations(session))


def _field(session: Session, name: str = "Plot A") -> FarmRow:
    farm = FarmRow(name="Green Valley")
    session.add(farm)
    session.flush()
    field = FieldRow(farm_id=farm.id, name=name, area_ha=5.0, soil_type="loam")
    session.add(field)
    session.commit()
    return field


def _ok(field_id, recommendation: FieldRecommendation, usage=None):
    text = recommendation.model_dump_json()
    usage = usage or SimpleNamespace(input_tokens=1, output_tokens=1)
    return SimpleNamespace(
        custom_id=str(field_id),
        result=SimpleNamespace(
            type="succeeded",
            message=SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], usage=usage),
        ),
    )


GOOD = FieldRecommendation(summary="Monitor emergence.", urgency="low", actions=["Walk the field"],
                           confidence="low", data_gaps=["Soil test"])


def test_each_field_becomes_one_request_with_the_structured_format():
    field_id = uuid4()
    [request] = batch.build_requests("rules", {field_id: "Field A: 3 ha"})
    assert request["custom_id"] == str(field_id)
    params = request["params"]
    assert params["messages"][0]["content"] == "Field A: 3 ha"
    assert params["thinking"] == {"type": "disabled"}
    assert params["max_tokens"] == settings.max_structured_tokens
    assert params["output_config"]["format"]["type"] == "json_schema"
    schema = params["output_config"]["format"]["schema"]
    assert "urgency" in schema["properties"]
    assert schema["additionalProperties"] is False


def test_submit_records_one_pending_row_per_field_with_the_text_sent(isolated_runs, session, monkeypatch):
    field = _field(session)
    service = _service(session)
    recs = _recommendations(session)
    monkeypatch.setattr(batch, "submit_batch", lambda requests: "msgbatch_test")

    batch_id = batch.submit(recs, service, [field.id])

    assert batch_id == "msgbatch_test"
    assert json.loads(batch.LAST_BATCH_FILE.read_text(encoding="utf-8"))["batch_id"] == "msgbatch_test"
    [row] = session.query(BatchAnswerRow).all()
    assert row.status == "pending"
    assert row.field_context == recs.field_context(field.id)
    assert row.model == settings.model


def test_collect_saves_valid_answers_and_records_bad_ones(isolated_runs, session, monkeypatch):
    good, bad = _field(session, "Good"), _field(session, "Bad")
    service = _service(session)
    service.record_submission("b1", datetime.now(UTC), settings.model,
                              {good.id: "Field Good", bad.id: "Field Bad"})
    batch.LAST_BATCH_FILE.parent.mkdir(parents=True)
    batch.LAST_BATCH_FILE.write_text(json.dumps({"batch_id": "b1"}), encoding="utf-8")
    results = [
        _ok(good.id, GOOD),
        SimpleNamespace(custom_id=str(bad.id), result=SimpleNamespace(
            type="succeeded",
            message=SimpleNamespace(content=[SimpleNamespace(type="text", text="not json")],
                                    usage=SimpleNamespace(input_tokens=1, output_tokens=1)),
        )),
    ]
    monkeypatch.setattr(batch, "batch_status", lambda _id: "ended")
    monkeypatch.setattr(batch, "batch_results", lambda _id: results)

    summary = batch.collect(service)

    assert summary["saved"] == 1
    assert [e["field_id"] for e in summary["errors"]] == [str(bad.id)]
    saved = session.query(BatchAnswerRow).filter_by(field_id=good.id).one()
    assert saved.status == "saved"
    assert saved.summary == "Monitor emergence."
    assert saved.actions == ["Walk the field"]
    failed = session.query(BatchAnswerRow).filter_by(field_id=bad.id).one()
    assert failed.status == "failed"
    assert failed.summary is None
    assert "did not match the format" in failed.error
    assert not (batch.RUNS_DIR / "b1").exists()  # nothing is written beside the database


def test_collect_stores_tokens_and_batch_price_per_field(isolated_runs, session, monkeypatch):
    field = _field(session)
    service = _service(session)
    service.record_submission("b2", datetime.now(UTC), settings.model, {field.id: "Field"})
    batch.LAST_BATCH_FILE.parent.mkdir(parents=True)
    batch.LAST_BATCH_FILE.write_text(json.dumps({"batch_id": "b2"}), encoding="utf-8")
    usage = SimpleNamespace(input_tokens=1000, output_tokens=100)
    monkeypatch.setattr(batch, "batch_status", lambda _id: "ended")
    monkeypatch.setattr(batch, "batch_results", lambda _id: [_ok(field.id, GOOD, usage)])
    monkeypatch.setattr(batch.settings, "model", "claude-haiku-5-5")

    summary = batch.collect(service)

    # Haiku 5.5: $0.10 in and $0.50 out per 1M tokens, at half price for batches.
    expected = round(0.5 * (1000 * 0.10 + 100 * 0.50) / 1_000_000, 6)
    assert summary["total_cost_usd"] == expected
    row = session.query(BatchAnswerRow).filter_by(field_id=field.id).one()
    assert row.input_tokens == 1000
    assert row.output_tokens == 100
    assert row.cost_usd == expected


def test_collect_twice_does_not_save_twice(isolated_runs, session, monkeypatch):
    field = _field(session)
    service = _service(session)
    service.record_submission("b3", datetime.now(UTC), settings.model, {field.id: "Field"})
    batch.LAST_BATCH_FILE.parent.mkdir(parents=True)
    batch.LAST_BATCH_FILE.write_text(json.dumps({"batch_id": "b3"}), encoding="utf-8")
    monkeypatch.setattr(batch, "batch_status", lambda _id: "ended")
    monkeypatch.setattr(batch, "batch_results", lambda _id: [_ok(field.id, GOOD)])

    first = batch.collect(service)
    second = batch.collect(service)

    assert first["saved"] == 1
    assert second["saved"] == 0
    assert "already collected" in second["message"]


def test_collect_reports_progress_while_the_batch_is_running(isolated_runs, session, monkeypatch):
    batch.LAST_BATCH_FILE.parent.mkdir(parents=True)
    batch.LAST_BATCH_FILE.write_text(json.dumps({"batch_id": "b4"}), encoding="utf-8")
    monkeypatch.setattr(batch, "batch_status", lambda _id: "in_progress")
    summary = batch.collect(_service(session))
    assert summary["status"] == "in_progress"
    assert summary["saved"] == 0


def test_collect_before_any_submit_is_a_clear_error(isolated_runs, session):
    with pytest.raises(FileNotFoundError, match="No batch has been submitted"):
        batch.collect(_service(session))
