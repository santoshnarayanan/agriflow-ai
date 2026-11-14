"""Field endpoints. Fields are created under a farm and read or changed by their own id."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from agriflow.api.deps import FieldServiceDep
from agriflow.api.schemas import FieldIn
from agriflow.domain.field import Field

farm_fields_router = APIRouter(prefix="/farms/{farm_id}/fields", tags=["fields"])
fields_router = APIRouter(prefix="/fields", tags=["fields"])


@farm_fields_router.post("", response_model=Field, status_code=status.HTTP_201_CREATED)
def create_field(
    farm_id: UUID, body: FieldIn, service: FieldServiceDep
) -> Field:
    return service.create(farm_id, body.name, body.area_ha, body.soil_type)


@farm_fields_router.get("", response_model=list[Field])
def list_fields(farm_id: UUID, service: FieldServiceDep) -> list[Field]:
    return service.list_for_farm(farm_id)


@fields_router.get("/{field_id}", response_model=Field)
def get_field(field_id: UUID, service: FieldServiceDep) -> Field:
    return service.get(field_id)


@fields_router.put("/{field_id}", response_model=Field)
def update_field(
    field_id: UUID, body: FieldIn, service: FieldServiceDep
) -> Field:
    return service.update(field_id, body.name, body.area_ha, body.soil_type)


@fields_router.delete("/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_field(field_id: UUID, service: FieldServiceDep) -> Response:
    service.delete(field_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
