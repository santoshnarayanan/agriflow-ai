"""Database integration tests against Podman PostgreSQL 18 (agriflow_test)."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agriflow.db.models import CropRow, FarmRow, FieldRow


def _seed_farm_field_crop(session: Session) -> tuple[FarmRow, FieldRow, CropRow]:
    farm = FarmRow(name="Green Valley", region="Punjab")
    field = FieldRow(farm=farm, name="Plot A", area_ha=12.5, soil_type="loam")
    crop = CropRow(
        field=field,
        name="Wheat",
        variety="HD-2967",
        sown_on=date(2026, 11, 1),
        harvested_on=date(2027, 4, 15),
    )
    session.add_all([farm, field, crop])
    session.commit()
    return farm, field, crop


def test_farm_field_crop_round_trip(session: Session):
    farm, _field, _crop = _seed_farm_field_crop(session)
    session.expire_all()

    loaded = session.get(FarmRow, farm.id)
    assert loaded is not None
    assert loaded.name == "Green Valley"
    assert [f.name for f in loaded.fields] == ["Plot A"]
    assert loaded.fields[0].crops[0].name == "Wheat"


def test_deleting_farm_cascades_to_fields_and_crops(session: Session):
    farm, field, crop = _seed_farm_field_crop(session)

    session.delete(farm)
    session.commit()

    assert session.scalar(select(FieldRow).where(FieldRow.id == field.id)) is None
    assert session.scalar(select(CropRow).where(CropRow.id == crop.id)) is None


def test_field_with_missing_farm_is_rejected(session: Session):
    import uuid

    session.add(FieldRow(farm_id=uuid.uuid4(), name="Orphan", area_ha=1.0))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_created_at_is_set_by_database(session: Session):
    farm = FarmRow(name="Timed Farm")
    session.add(farm)
    session.commit()
    session.refresh(farm)
    assert farm.created_at is not None
