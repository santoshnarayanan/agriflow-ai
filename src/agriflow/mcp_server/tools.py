"""The tool functions behind the MCP server. Each one takes a database session and returns plain
JSON-ready data, so the tests can call them directly and the server only adds the protocol.

CCA topics: tool design. Each tool has one clear job, a clear name and a read-only annotation,
and a missing record becomes a clear message for the client instead of a crash.
"""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from agriflow.repositories.batch_answer_repository import BatchAnswerRepository
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.crop_service import CropService
from agriflow.services.errors import NotFoundError
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService
from agriflow.services.recommendation_service import RecommendationService
from agriflow.weather.open_meteo import WeatherUnavailableError, get_forecast


def _fields(session: Session) -> FieldService:
    return FieldService(FarmRepository(session), FieldRepository(session))


def _crops(session: Session) -> CropService:
    return CropService(FieldRepository(session), CropRepository(session))


def list_farms(session: Session) -> list[dict[str, Any]]:
    """Every farm, with its id, name and region."""
    return [farm.model_dump(mode="json") for farm in FarmService(FarmRepository(session)).list()]


def list_fields(session: Session, farm_id: UUID) -> list[dict[str, Any]]:
    """The fields on one farm. Use list_farms first to find the farm id."""
    try:
        fields = _fields(session).list_for_farm(farm_id)
    except NotFoundError as exc:
        raise ValueError(str(exc)) from exc
    return [field.model_dump(mode="json") for field in fields]


def get_field(session: Session, field_id: UUID) -> dict[str, Any]:
    """One field, with its crops. Area is in hectares, and dates are ISO 8601."""
    try:
        field = _fields(session).get(field_id)
    except NotFoundError as exc:
        raise ValueError(str(exc)) from exc
    crops = _crops(session).list_for_field(field_id)
    return {**field.model_dump(mode="json"), "crops": [c.model_dump(mode="json") for c in crops]}


def get_batch_answer(session: Session, field_id: UUID) -> dict[str, Any] | None:
    """The newest saved nightly-batch answer for a field, or None if there is none.

    Reads the database only. It does not call Claude, so it costs nothing.
    """
    fields = _fields(session)
    recommendations = RecommendationService(fields, _crops(session))
    answers = BatchAnswerService(BatchAnswerRepository(session), recommendations)
    try:
        view = answers.latest_for_field(field_id)
    except NotFoundError as exc:
        raise ValueError(str(exc)) from exc
    return None if view is None else view.model_dump(mode="json")


def get_weather_forecast(latitude: float, longitude: float, days: int = 3) -> dict[str, Any]:
    """Live forecast for a place: the current weather and a daily outlook. Calls Open-Meteo.

    It doesn't read the database, and it needs coordinates, because farms store a region name only.
    """
    try:
        return get_forecast(latitude, longitude, days)
    except WeatherUnavailableError as exc:
        raise ValueError(str(exc)) from exc
