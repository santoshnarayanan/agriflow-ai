"""Crop use cases. A crop must be planted in an existing field."""

from datetime import date
from uuid import UUID

from agriflow.domain.crop import Crop
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.errors import BusinessRuleError, NotFoundError


class CropService:
    def __init__(self, fields: FieldRepository, crops: CropRepository) -> None:
        self._fields = fields
        self._crops = crops

    def plant(
        self,
        field_id: UUID,
        name: str,
        variety: str | None = None,
        sown_on: date | None = None,
        harvested_on: date | None = None,
    ) -> Crop:
        if self._fields.get(field_id) is None:
            # Rule: a crop must be planted in a field that exists.
            raise BusinessRuleError(f"Field {field_id} does not exist")
        try:
            crop = Crop(
                field_id=field_id,
                name=name.strip(),
                variety=variety,
                sown_on=sown_on,
                harvested_on=harvested_on,
            )
        except ValueError as exc:
            raise BusinessRuleError(str(exc)) from exc
        return self._crops.add(crop)

    def get(self, crop_id: UUID) -> Crop:
        crop = self._crops.get(crop_id)
        if crop is None:
            raise NotFoundError(f"Crop {crop_id} not found")
        return crop

    def list_for_field(self, field_id: UUID) -> list[Crop]:
        if self._fields.get(field_id) is None:
            raise NotFoundError(f"Field {field_id} not found")
        return self._crops.list_for_field(field_id)

    def remove(self, crop_id: UUID) -> None:
        if not self._crops.delete(crop_id):
            raise NotFoundError(f"Crop {crop_id} not found")
