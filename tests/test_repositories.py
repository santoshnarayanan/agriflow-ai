"""Repository integration tests against Podman PostgreSQL 18 (agriflow_test)."""

from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from agriflow.domain.crop import Crop
from agriflow.domain.farm import Farm
from agriflow.domain.field import Field
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository


def test_farm_add_get_list_update_delete(session: Session):
    repo = FarmRepository(session)
    farm = repo.add(Farm(name="Green Valley", region="Punjab"))

    assert repo.get(farm.id).name == "Green Valley"
    assert [f.name for f in repo.list()] == ["Green Valley"]

    updated = repo.update(farm.model_copy(update={"name": "Blue Valley"}))
    assert updated.name == "Blue Valley"

    assert repo.delete(farm.id) is True
    assert repo.get(farm.id) is None


def test_get_missing_farm_returns_none(session: Session):
    assert FarmRepository(session).get(uuid4()) is None


def test_field_list_is_scoped_to_farm(session: Session):
    farms = FarmRepository(session)
    fields = FieldRepository(session)
    a = farms.add(Farm(name="Farm A"))
    b = farms.add(Farm(name="Farm B"))
    fields.add(Field(farm_id=a.id, name="A1", area_ha=2.0))
    fields.add(Field(farm_id=b.id, name="B1", area_ha=3.0))

    assert [f.name for f in fields.list_for_farm(a.id)] == ["A1"]


def test_crop_list_is_scoped_to_field(session: Session):
    farms = FarmRepository(session)
    fields = FieldRepository(session)
    crops = CropRepository(session)
    farm = farms.add(Farm(name="Farm"))
    field = fields.add(Field(farm_id=farm.id, name="Plot", area_ha=4.0))
    crops.add(Crop(field_id=field.id, name="Wheat", sown_on=date(2026, 11, 1)))
    crops.add(Crop(field_id=field.id, name="Mustard", sown_on=date(2026, 10, 1)))

    names = [c.name for c in crops.list_for_field(field.id)]
    assert names == ["Mustard", "Wheat"]  # ordered by sowing date
