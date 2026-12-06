"""Agronomist chat: builds the prompt from farm data and limits what is sent to Claude.

CCA topics: system prompts, grounding answers in data, context management
(only the recent turns are sent), and cost control.
"""

from uuid import UUID

from agriflow.services.crop_service import CropService
from agriflow.services.errors import BusinessRuleError
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService

# Only the most recent turns are sent to Claude. Older turns are dropped to save tokens.
MAX_HISTORY_TURNS = 10
MAX_FIELDS_IN_CONTEXT = 20

AGRONOMIST_RULES = """You are an agronomist assistant inside AGRIFLOW-AI, a farm management app.
- Answer in plain language that a farmer can act on.
- Use only the farm data given below. If the data needed is missing, say so; do not invent measurements.
- Keep answers short: under 200 words unless the user asks for detail.
- For serious crop or safety decisions, recommend confirming with a local extension officer or agronomist."""

# Only the Chat screen gets this. The Assistant screen can look up soil, forecast and weather data.
CHAT_LIMITS = (
    "This chat cannot see soil moisture or soil temperature readings, soil moisture forecasts, weather readings or irrigation records. "
    "For a question about those, say so in one sentence and tell the user to ask on the Assistant "
    "screen, which can look them up for the selected farm."
)


class ChatService:
    def __init__(
        self, farms: FarmService, fields: FieldService, crops: CropService
    ) -> None:
        self._farms = farms
        self._fields = fields
        self._crops = crops

    def prepare(
        self, farm_id: UUID | None, messages: list[dict]
    ) -> tuple[str, list[dict]]:
        """Return (system prompt, trimmed history). Raises domain errors before streaming starts."""
        if not messages or messages[-1]["role"] != "user":
            raise BusinessRuleError("The last message must be from the user")

        system = AGRONOMIST_RULES + "\n" + CHAT_LIMITS
        if farm_id is not None:
            system += "\n\n" + self._farm_context(farm_id)

        history = messages[-MAX_HISTORY_TURNS:]
        # After trimming, the conversation must still open with a user message.
        while history and history[0]["role"] != "user":
            history = history[1:]
        return system, history

    def _farm_context(self, farm_id: UUID) -> str:
        farm = self._farms.get(farm_id)
        lines = [f"Farm: {farm.name}" + (f" ({farm.region})" if farm.region else "")]

        fields = self._fields.list_for_farm(farm_id)[:MAX_FIELDS_IN_CONTEXT]
        if not fields:
            lines.append("No fields recorded yet.")
        for field in fields:
            soil = f", soil {field.soil_type}" if field.soil_type else ""
            lines.append(f"- Field {field.name}: {field.area_ha} ha{soil}")
            for crop in self._crops.list_for_field(field.id):
                dates = ""
                if crop.sown_on:
                    dates += f", sown {crop.sown_on.isoformat()}"
                if crop.harvested_on:
                    dates += f", harvest {crop.harvested_on.isoformat()}"
                variety = f" ({crop.variety})" if crop.variety else ""
                lines.append(f"    - Crop {crop.name}{variety}{dates}")

        return "Farm data:\n" + "\n".join(lines)
