"""Batch answers: the stored answer for a field, and whether the field changed since the batch.

Phase 9.5. Database tests against the Podman test database (agriflow_test); no calls to Claude."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from agriflow.agents.schemas import FieldRecommendation
from agriflow.db.models import FarmRow, FieldRow
from agriflow.repositories.batch_answer_repository import BatchAnswerRepository
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.crop_service import CropService
from agriflow.services.field_service import FieldService
from agriflow.services.recommendation_service import RecommendationService


def _recommendations(session: Session) -> RecommendationService:
    fields = FieldService(FarmRepository(session), FieldRepository(session))
    crops = CropService(FieldRepository(session), CropRepository(session))
    return RecommendationService(fields, crops)


def _service(session: Session) -> BatchAnswerService:
    return BatchAnswerService(BatchAnswerRepository(session), _recommendations(session))


def _field(session: Session) -> FieldRow:
    farm = FarmRow(name="Green Valley")
    session.add(farm)
    session.flush()
    field = FieldRow(farm_id=farm.id, name="Plot A", area_ha=7.5, soil_type="loam")
    session.add(field)
    session.commit()
    return field


def _batch_answer(service: BatchAnswerService, session: Session, field_id, batch_id="b1"):
    context = _recommendations(session).field_context(field_id)
    service.record_submission(batch_id, datetime.now(UTC), "claude-haiku-5-5", {field_id: context})
    service.record_result(
        batch_id,
        field_id,
        recommendation=FieldRecommendation(summary="Monitor emergence.", urgency="low",
                                           actions=["Walk the field"], confidence="low", data_gaps=[]),
        error=None,
        usage={"input_tokens": 10, "output_tokens": 5, "cache_read_tokens": 0,
               "cache_write_tokens": 0, "cost_usd": 0.000002},
        saved_at=datetime.now(UTC),
    )


def test_no_answer_until_a_batch_is_saved(session: Session):
    field = _field(session)
    assert _service(session).latest_for_field(field.id) is None


def test_saved_answer_is_served_and_not_stale_while_the_field_is_unchanged(session: Session):
    field = _field(session)
    service = _service(session)
    _batch_answer(service, session, field.id)

    view = service.latest_for_field(field.id)

    assert view.summary == "Monitor emergence."
    assert view.actions == ["Walk the field"]
    assert view.cost_usd == 0.000002
    assert view.stale is False


def test_answer_is_flagged_stale_once_the_field_changes(session: Session):
    field = _field(session)
    service = _service(session)
    _batch_answer(service, session, field.id)

    row = session.get(FieldRow, field.id)
    row.area_ha = 9.0
    session.commit()

    assert service.latest_for_field(field.id).stale is True


def test_pending_rows_are_not_served(session: Session):
    field = _field(session)
    service = _service(session)
    context = _recommendations(session).field_context(field.id)
    service.record_submission("b2", datetime.now(UTC), "claude-haiku-5-5", {field.id: context})
    assert service.latest_for_field(field.id) is None


def test_route_returns_404_then_the_saved_answer(client, session: Session):
    farm = client.post("/farms", json={"name": "Green Valley", "region": "Punjab"}).json()
    field = client.post(f"/farms/{farm['id']}/fields",
                        json={"name": "Plot A", "area_ha": 7.5, "soil_type": "loam"}).json()

    missing = client.get(f"/fields/{field['id']}/batch-answer")
    assert missing.status_code == 404

    _batch_answer(_service(session), session, field["id"])
    response = client.get(f"/fields/{field['id']}/batch-answer")

    assert response.status_code == 200
    body = response.json()
    assert body["summary"] == "Monitor emergence."
    assert body["stale"] is False
