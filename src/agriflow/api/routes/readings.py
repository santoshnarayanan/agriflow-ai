"""Read-only endpoints for soil, weather and irrigation readings (Phase 10).

Routes stay thin: validate the query, call ReadingService, return its summary. Every response
carries a `sources` list, so a simulated series is labelled as simulated.
"""

from uuid import UUID

from fastapi import APIRouter, Query

from agriflow.api.deps import ReadingServiceDep

router = APIRouter(tags=["readings"])


@router.get("/fields/{field_id}/soil-moisture")
def soil_moisture(
    field_id: UUID, service: ReadingServiceDep, days: int = Query(7, ge=1, le=30)
) -> dict:
    return service.soil_moisture_summary(field_id, days)


@router.get("/fields/{field_id}/soil-temperature")
def soil_temperature(
    field_id: UUID, service: ReadingServiceDep, days: int = Query(7, ge=1, le=30)
) -> dict:
    return service.soil_temperature_summary(field_id, days)


@router.get("/fields/{field_id}/soil-moisture/daily")
def soil_moisture_daily(
    field_id: UUID, service: ReadingServiceDep, days: int = Query(30, ge=1, le=30)
) -> dict:
    return service.soil_moisture_daily(field_id, days)


@router.get("/fields/{field_id}/soil-moisture/forecast")
def soil_moisture_forecast(
    field_id: UUID, service: ReadingServiceDep, hours: int = Query(24, ge=1, le=72)
) -> dict:
    return service.soil_moisture_forecast(field_id, hours)


@router.get("/fields/{field_id}/soil-moisture/scorecard")
def soil_moisture_scorecard(
    field_id: UUID, service: ReadingServiceDep, holdout_hours: int = Query(168, ge=24, le=720)
) -> dict:
    return service.soil_moisture_scorecard(field_id, holdout_hours)


@router.get("/fields/{field_id}/irrigation")
def irrigation(
    field_id: UUID, service: ReadingServiceDep, days: int = Query(14, ge=1, le=30)
) -> dict:
    return service.irrigation_summary(field_id, days)


@router.get("/farms/{farm_id}/weather")
def weather(
    farm_id: UUID, service: ReadingServiceDep, days: int = Query(7, ge=1, le=30)
) -> dict:
    return service.weather_summary(farm_id, days)
