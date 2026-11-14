"""Field repository: the only code that queries the fields table."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from agriflow.db.models import FieldRow
from agriflow.domain.field import Field


def _to_domain(row: FieldRow) -> Field:
    return Field(
        id=row.id,
        farm_id=row.farm_id,
        name=row.name,
        area_ha=row.area_ha,
        soil_type=row.soil_type,
    )


class FieldRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, field: Field) -> Field:
        row = FieldRow(
            id=field.id,
            farm_id=field.farm_id,
            name=field.name,
            area_ha=field.area_ha,
            soil_type=field.soil_type,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return _to_domain(row)

    def get(self, field_id: UUID) -> Field | None:
        row = self._session.get(FieldRow, field_id)
        return _to_domain(row) if row else None

    def list_for_farm(self, farm_id: UUID) -> list[Field]:
        stmt = select(FieldRow).where(FieldRow.farm_id == farm_id).order_by(FieldRow.name)
        return [_to_domain(r) for r in self._session.scalars(stmt).all()]

    def update(self, field: Field) -> Field | None:
        row = self._session.get(FieldRow, field.id)
        if row is None:
            return None
        row.name = field.name
        row.area_ha = field.area_ha
        row.soil_type = field.soil_type
        self._session.commit()
        self._session.refresh(row)
        return _to_domain(row)

    def delete(self, field_id: UUID) -> bool:
        row = self._session.get(FieldRow, field_id)
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True
