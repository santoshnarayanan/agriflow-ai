"""Field use cases. A field must belong to an existing farm."""

from uuid import UUID

from pydantic import ValidationError

from agriflow.domain.field import Field
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.errors import BusinessRuleError, NotFoundError


class FieldService:
    def __init__(self, farms: FarmRepository, fields: FieldRepository) -> None:
        self._farms = farms
        self._fields = fields

    def create(
        self, farm_id: UUID, name: str, area_ha: float, soil_type: str | None = None
    ) -> Field:
        if self._farms.get(farm_id) is None:
            # Rule: a field must belong to a farm that exists.
            raise BusinessRuleError(f"Farm {farm_id} does not exist")
        return self._fields.add(
            Field(farm_id=farm_id, name=name.strip(), area_ha=area_ha, soil_type=soil_type)
        )

    def get(self, field_id: UUID) -> Field:
        field = self._fields.get(field_id)
        if field is None:
            raise NotFoundError(f"Field {field_id} not found")
        return field

    def list_for_farm(self, farm_id: UUID) -> list[Field]:
        if self._farms.get(farm_id) is None:
            raise NotFoundError(f"Farm {farm_id} not found")
        return self._fields.list_for_farm(farm_id)

    def update(
        self, field_id: UUID, name: str, area_ha: float, soil_type: str | None = None
    ) -> Field:
        current = self.get(field_id)
        updated = current.model_copy(
            update={"name": name.strip(), "area_ha": area_ha, "soil_type": soil_type}
        )
        # Re-validate through the domain model so area_ha > 0 is enforced on update too.
        try:
            Field.model_validate(updated.model_dump())
        except ValidationError as exc:
            raise BusinessRuleError(str(exc)) from exc
        result = self._fields.update(updated)
        if result is None:
            raise NotFoundError(f"Field {field_id} not found")
        return result

    def delete(self, field_id: UUID) -> None:
        if not self._fields.delete(field_id):
            raise NotFoundError(f"Field {field_id} not found")
