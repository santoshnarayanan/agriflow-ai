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
from agriflow.repositories.reading_repository import ReadingRepository
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.crop_service import CropService
from agriflow.services.errors import BusinessRuleError, NotFoundError
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService
from agriflow.services.reading_service import ReadingService
from agriflow.services.recommendation_service import RecommendationService
from agriflow.weather.open_meteo import WeatherUnavailableError, get_forecast


def _fields(session: Session) -> FieldService:
    return FieldService(FarmRepository(session), FieldRepository(session))


def _crops(session: Session) -> CropService:
    return CropService(FieldRepository(session), CropRepository(session))


def _readings(session: Session) -> ReadingService:
    return ReadingService(
        _fields(session), FarmService(FarmRepository(session)), ReadingRepository(session)
    )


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


def soil_moisture_summary(session: Session, field_id: UUID, days: int = 7) -> dict[str, Any]:
    """Soil moisture for one field over the last few days: latest value, range, daily averages."""
    try:
        return _readings(session).soil_moisture_summary(field_id, days)
    except (NotFoundError, BusinessRuleError) as exc:
        raise ValueError(str(exc)) from exc


def irrigation_summary(session: Session, field_id: UUID, days: int = 14) -> dict[str, Any]:
    """Watering events for one field over the last few days, with the total water applied."""
    try:
        return _readings(session).irrigation_summary(field_id, days)
    except (NotFoundError, BusinessRuleError) as exc:
        raise ValueError(str(exc)) from exc


def get_farm_weather(session: Session, farm_id: UUID, days: int = 3) -> dict[str, Any]:
    """Live forecast for a farm, using the coordinates stored on it. Calls Open-Meteo."""
    try:
        farm = FarmService(FarmRepository(session)).get(farm_id)
    except NotFoundError as exc:
        raise ValueError(str(exc)) from exc
    if farm.latitude is None or farm.longitude is None:
        raise ValueError(
            f"{farm.name} has no coordinates yet. Add latitude and longitude to the farm "
            "with PUT /farms/{id}, then try again."
        )
    try:
        forecast = get_forecast(farm.latitude, farm.longitude, days)
    except WeatherUnavailableError as exc:
        raise ValueError(str(exc)) from exc
    return {"farm": {"id": str(farm.id), "name": farm.name}, **forecast}


def farm_summary_text(session: Session) -> str:
    """A short plain-text overview of every farm and its fields, for the farm summary resource."""
    lines: list[str] = []
    for farm in FarmService(FarmRepository(session)).list():
        fields = _fields(session).list_for_farm(farm.id)
        area = sum(f.area_ha for f in fields)
        place = f" ({farm.region})" if farm.region else ""
        count = f"{len(fields)} field" + ("" if len(fields) == 1 else "s")
        lines.append(f"{farm.name}{place}: {count}, {area:.1f} ha in total")
        for field in fields:
            lines.append(
                f"  - {field.name}: {field.area_ha} ha, soil {field.soil_type or 'not recorded'}"
            )
    return "\n".join(lines) if lines else "No farms yet."


def get_weather_forecast(latitude: float, longitude: float, days: int = 3) -> dict[str, Any]:
    """Live forecast for a place: the current weather and a daily outlook. Calls Open-Meteo.

    It doesn't read the database, and it needs coordinates, because farms store a region name only.
    """
    try:
        return get_forecast(latitude, longitude, days)
    except WeatherUnavailableError as exc:
        raise ValueError(str(exc)) from exc
