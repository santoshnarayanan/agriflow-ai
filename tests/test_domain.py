"""Domain rules. Pure Python, no database, no network."""

from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agriflow.domain.crop import Crop
from agriflow.domain.farm import Farm
from agriflow.domain.field import Field


def test_farm_requires_a_name():
    with pytest.raises(ValidationError):
        Farm(name="")


def test_farm_gets_id_and_timestamp_by_default():
    farm = Farm(name="Green Valley")
    assert farm.id is not None
    assert farm.created_at.tzinfo is not None  # timezone-aware UTC


def test_field_area_must_be_positive():
    with pytest.raises(ValidationError):
        Field(farm_id=uuid4(), name="Plot A", area_ha=0)


def test_field_accepts_valid_area_in_hectares():
    field = Field(farm_id=uuid4(), name="Plot A", area_ha=12.5)
    assert field.area_ha == 12.5


def test_crop_harvest_cannot_precede_sowing():
    with pytest.raises(ValidationError):
        Crop(
            field_id=uuid4(),
            name="Wheat",
            sown_on=date(2026, 5, 1),
            harvested_on=date(2026, 4, 1),
        )


def test_crop_with_ordered_dates_is_valid():
    crop = Crop(
        field_id=uuid4(),
        name="Wheat",
        sown_on=date(2026, 5, 1),
        harvested_on=date(2026, 9, 1),
    )
    assert crop.name == "Wheat"
