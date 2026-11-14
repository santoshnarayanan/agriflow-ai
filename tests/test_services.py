"""Service tests with in-memory fake repositories. No database, no network.

CCA topic: test business rules in isolation by swapping the data layer for a fake.
"""

from datetime import date
from uuid import UUID, uuid4

import pytest

from agriflow.domain.crop import Crop
from agriflow.services.crop_service import CropService
from agriflow.services.errors import BusinessRuleError, NotFoundError
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService


class FakeStore:
    """Holds rows in a dict. Quacks like the three repositories."""

    def __init__(self) -> None:
        self.rows: dict[UUID, object] = {}

    def add(self, item):
        self.rows[item.id] = item
        return item

    def get(self, item_id):
        return self.rows.get(item_id)

    def update(self, item):
        if item.id not in self.rows:
            return None
        self.rows[item.id] = item
        return item

    def delete(self, item_id) -> bool:
        return self.rows.pop(item_id, None) is not None

    def list(self):
        return list(self.rows.values())

    def list_for_farm(self, farm_id):
        return [f for f in self.rows.values() if f.farm_id == farm_id]

    def list_for_field(self, field_id):
        return [c for c in self.rows.values() if c.field_id == field_id]


@pytest.fixture()
def stores():
    return {"farms": FakeStore(), "fields": FakeStore(), "crops": FakeStore()}


@pytest.fixture()
def farm_service(stores):
    return FarmService(stores["farms"])


@pytest.fixture()
def field_service(stores):
    return FieldService(stores["farms"], stores["fields"])


@pytest.fixture()
def crop_service(stores):
    return CropService(stores["fields"], stores["crops"])


# --- Farm ---------------------------------------------------------------

def test_create_farm_strips_whitespace(farm_service):
    farm = farm_service.create("  Green Valley  ", region="Punjab")
    assert farm.name == "Green Valley"
    assert farm.region == "Punjab"


def test_get_missing_farm_raises_not_found(farm_service):
    with pytest.raises(NotFoundError):
        farm_service.get(uuid4())


def test_rename_farm_updates_name(farm_service):
    farm = farm_service.create("Old name")
    renamed = farm_service.rename(farm.id, "New name")
    assert renamed.name == "New name"


# --- Field --------------------------------------------------------------

def test_field_requires_existing_farm(field_service):
    with pytest.raises(BusinessRuleError):
        field_service.create(uuid4(), "Plot A", area_ha=5)


def test_create_field_under_existing_farm(farm_service, field_service):
    farm = farm_service.create("Farm")
    field = field_service.create(farm.id, "Plot A", area_ha=5.0, soil_type="loam")
    assert field.farm_id == farm.id


def test_field_update_rejects_zero_area(farm_service, field_service):
    farm = farm_service.create("Farm")
    field = field_service.create(farm.id, "Plot A", area_ha=5.0)
    with pytest.raises(BusinessRuleError):
        field_service.update(field.id, "Plot A", area_ha=0)


def test_list_fields_for_missing_farm_raises(field_service):
    with pytest.raises(NotFoundError):
        field_service.list_for_farm(uuid4())


# --- Crop ---------------------------------------------------------------

def test_crop_requires_existing_field(crop_service):
    with pytest.raises(BusinessRuleError):
        crop_service.plant(uuid4(), "Wheat")


def test_crop_rejects_harvest_before_sowing(farm_service, field_service, crop_service):
    farm = farm_service.create("Farm")
    field = field_service.create(farm.id, "Plot A", area_ha=5.0)
    with pytest.raises(BusinessRuleError):
        crop_service.plant(
            field.id, "Wheat", sown_on=date(2026, 5, 1), harvested_on=date(2026, 4, 1)
        )


def test_plant_crop_in_existing_field(farm_service, field_service, crop_service):
    farm = farm_service.create("Farm")
    field = field_service.create(farm.id, "Plot A", area_ha=5.0)
    crop = crop_service.plant(field.id, "Wheat", variety="HD-2967")
    assert isinstance(crop, Crop)
    assert crop_service.list_for_field(field.id) == [crop]
