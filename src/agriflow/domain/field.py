"""Field: a plot of land inside a Farm. Area is in hectares (see agronomy-domain skill)."""

from uuid import UUID, uuid4

from pydantic import BaseModel
from pydantic import Field as PydanticField


class Field(BaseModel):
    id: UUID = PydanticField(default_factory=uuid4)
    farm_id: UUID
    name: str = PydanticField(min_length=1, max_length=200)
    area_ha: float = PydanticField(gt=0, description="Area in hectares")
    soil_type: str | None = PydanticField(default=None, max_length=100)
