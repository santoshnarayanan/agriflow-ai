"""Crop repository: the only code that queries the crops table."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from agriflow.db.models import CropRow
from agriflow.domain.crop import Crop


def _to_domain(row: CropRow) -> Crop:
    return Crop(
        id=row.id,
        field_id=row.field_id,
        name=row.name,
        variety=row.variety,
        sown_on=row.sown_on,
        harvested_on=row.harvested_on,
    )


class CropRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, crop: Crop) -> Crop:
        row = CropRow(
            id=crop.id,
            field_id=crop.field_id,
            name=crop.name,
            variety=crop.variety,
            sown_on=crop.sown_on,
            harvested_on=crop.harvested_on,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return _to_domain(row)

    def get(self, crop_id: UUID) -> Crop | None:
        row = self._session.get(CropRow, crop_id)
        return _to_domain(row) if row else None

    def list_for_field(self, field_id: UUID) -> list[Crop]:
        stmt = select(CropRow).where(CropRow.field_id == field_id).order_by(CropRow.sown_on)
        return [_to_domain(r) for r in self._session.scalars(stmt).all()]

    def delete(self, crop_id: UUID) -> bool:
        row = self._session.get(CropRow, crop_id)
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True
