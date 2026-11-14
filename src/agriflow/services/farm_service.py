"""Farm use cases. Business rules live here, not in the repository or the API."""

from uuid import UUID

from agriflow.domain.farm import Farm
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.services.errors import NotFoundError


class FarmService:
    def __init__(self, farms: FarmRepository) -> None:
        self._farms = farms

    def create(self, name: str, region: str | None = None) -> Farm:
        return self._farms.add(Farm(name=name.strip(), region=region))

    def get(self, farm_id: UUID) -> Farm:
        farm = self._farms.get(farm_id)
        if farm is None:
            raise NotFoundError(f"Farm {farm_id} not found")
        return farm

    def list(self) -> list[Farm]:
        return self._farms.list()

    def rename(self, farm_id: UUID, name: str, region: str | None = None) -> Farm:
        current = self.get(farm_id)
        updated = current.model_copy(update={"name": name.strip(), "region": region})
        result = self._farms.update(updated)
        if result is None:
            raise NotFoundError(f"Farm {farm_id} not found")
        return result

    def delete(self, farm_id: UUID) -> None:
        if not self._farms.delete(farm_id):
            raise NotFoundError(f"Farm {farm_id} not found")
