"""Farm endpoints. Routes stay thin: validate, call a service, return."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from agriflow.api.deps import FarmServiceDep
from agriflow.api.schemas import FarmIn
from agriflow.domain.farm import Farm

router = APIRouter(prefix="/farms", tags=["farms"])


@router.post("", response_model=Farm, status_code=status.HTTP_201_CREATED)
def create_farm(body: FarmIn, service: FarmServiceDep) -> Farm:
    return service.create(body.name, body.region, body.latitude, body.longitude)


@router.get("", response_model=list[Farm])
def list_farms(service: FarmServiceDep) -> list[Farm]:
    return service.list()


@router.get("/{farm_id}", response_model=Farm)
def get_farm(farm_id: UUID, service: FarmServiceDep) -> Farm:
    return service.get(farm_id)


@router.put("/{farm_id}", response_model=Farm)
def update_farm(
    farm_id: UUID, body: FarmIn, service: FarmServiceDep
) -> Farm:
    return service.rename(farm_id, body.name, body.region, body.latitude, body.longitude)


@router.delete("/{farm_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_farm(farm_id: UUID, service: FarmServiceDep) -> Response:
    service.delete(farm_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
