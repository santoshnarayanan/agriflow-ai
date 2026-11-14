"""Crop endpoints. Crops are planted in a field and read or removed by their own id."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from agriflow.api.deps import CropServiceDep
from agriflow.api.schemas import CropIn
from agriflow.domain.crop import Crop

field_crops_router = APIRouter(prefix="/fields/{field_id}/crops", tags=["crops"])
crops_router = APIRouter(prefix="/crops", tags=["crops"])


@field_crops_router.post("", response_model=Crop, status_code=status.HTTP_201_CREATED)
def plant_crop(
    field_id: UUID, body: CropIn, service: CropServiceDep
) -> Crop:
    return service.plant(
        field_id,
        body.name,
        variety=body.variety,
        sown_on=body.sown_on,
        harvested_on=body.harvested_on,
    )


@field_crops_router.get("", response_model=list[Crop])
def list_crops(field_id: UUID, service: CropServiceDep) -> list[Crop]:
    return service.list_for_field(field_id)


@crops_router.get("/{crop_id}", response_model=Crop)
def get_crop(crop_id: UUID, service: CropServiceDep) -> Crop:
    return service.get(crop_id)


@crops_router.delete("/{crop_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_crop(crop_id: UUID, service: CropServiceDep) -> Response:
    service.remove(crop_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
