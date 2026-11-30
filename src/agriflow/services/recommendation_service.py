"""Field recommendations: structured output built from the field's own data.

The live call and the nightly batch both use field_context and system_prompt, so they
ask Claude the same question and get the same format back.
"""

from uuid import UUID

from agriflow.agents.schemas import FieldRecommendation
from agriflow.claude.client import parse_structured
from agriflow.services.chat_service import AGRONOMIST_RULES
from agriflow.services.crop_service import CropService
from agriflow.services.field_service import FieldService

RECOMMENDATION_TASK = (
    "Write a recommendation for this field. Use only the data below. "
    "List what is missing in data_gaps. Set confidence to low if key data is missing."
)


class RecommendationService:
    def __init__(self, fields: FieldService, crops: CropService) -> None:
        self._fields = fields
        self._crops = crops

    def system_prompt(self) -> str:
        return AGRONOMIST_RULES + "\n\n" + RECOMMENDATION_TASK

    def field_context(self, field_id: UUID) -> str:
        """The text describing one field and its crops."""
        field = self._fields.get(field_id)
        lines = [
            f"Field {field.name}: {field.area_ha} ha"
            + (f", soil {field.soil_type}" if field.soil_type else ", soil type not recorded")
        ]
        for crop in self._crops.list_for_field(field_id):
            dates = ""
            if crop.sown_on:
                dates += f", sown {crop.sown_on.isoformat()}"
            if crop.harvested_on:
                dates += f", harvest {crop.harvested_on.isoformat()}"
            lines.append(f"- Crop {crop.name}{dates}")
        if len(lines) == 1:
            lines.append("No crops recorded for this field.")
        return "\n".join(lines)

    def for_field(self, field_id: UUID) -> FieldRecommendation:
        messages = [{"role": "user", "content": self.field_context(field_id)}]
        return parse_structured(self.system_prompt(), messages, FieldRecommendation)
