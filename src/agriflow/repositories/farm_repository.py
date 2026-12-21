"""Farm repository: the only code that queries the farms table.

CCA topics: separation of concerns, data access isolated from business rules.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from agriflow.db.models import FarmRow
from agriflow.domain.farm import Farm


def _to_domain(row: FarmRow) -> Farm:
    return Farm(
        id=row.id,
        name=row.name,
        region=row.region,
        latitude=row.latitude,
        longitude=row.longitude,
        created_at=row.created_at,
    )


class FarmRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, farm: Farm) -> Farm:
        row = FarmRow(
            id=farm.id,
            name=farm.name,
            region=farm.region,
            latitude=farm.latitude,
            longitude=farm.longitude,
        )
        self._session.add(row)
        self._session.commit()
        self._session.refresh(row)
        return _to_domain(row)

    def get(self, farm_id: UUID) -> Farm | None:
        row = self._session.get(FarmRow, farm_id)
        return _to_domain(row) if row else None

    def list(self) -> list[Farm]:
        rows = self._session.scalars(select(FarmRow).order_by(FarmRow.name)).all()
        return [_to_domain(r) for r in rows]

    def update(self, farm: Farm) -> Farm | None:
        row = self._session.get(FarmRow, farm.id)
        if row is None:
            return None
        row.name = farm.name
        row.region = farm.region
        row.latitude = farm.latitude
        row.longitude = farm.longitude
        self._session.commit()
        self._session.refresh(row)
        return _to_domain(row)

    def delete(self, farm_id: UUID) -> bool:
        row = self._session.get(FarmRow, farm_id)
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True
