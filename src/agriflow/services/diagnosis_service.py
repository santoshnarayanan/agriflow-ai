"""Crop photo diagnosis: a photo goes to Claude vision, and a structured assessment comes back.

CCA topics: multimodal input, structured output, and treating the photo as evidence,
not as a final answer.
"""

import base64
from uuid import UUID

from agriflow.claude.client import parse_structured
from agriflow.documents.schemas import DiagnosisAssessment
from agriflow.documents.validation import CheckedImage, prepare_image
from agriflow.services.chat_service import AGRONOMIST_RULES
from agriflow.services.crop_service import CropService
from agriflow.services.field_service import FieldService

DIAGNOSIS_TASK = (
    "Look at the crop photo and assess it. Describe only what is visible. "
    "Give likely issues, safe next steps, and say what the photo cannot show. "
    "Set confidence to low when the cause could be several things, and set seek_expert "
    "to true when a person should look at the crop. Never claim a certain diagnosis."
)


class DiagnosisService:
    def __init__(self, fields: FieldService, crops: CropService) -> None:
        self._fields = fields
        self._crops = crops

    def diagnose(self, image: CheckedImage, field_id: UUID | None = None) -> DiagnosisAssessment:
        image = prepare_image(image)
        context = ""
        if field_id is not None:
            field = self._fields.get(field_id)
            crops = [c.name for c in self._crops.list_for_field(field_id)]
            context = f"Field: {field.name}, {field.area_ha} ha. Crops: {', '.join(crops) or 'none recorded'}."

        system = AGRONOMIST_RULES + "\n\n" + DIAGNOSIS_TASK
        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": image.media_type,
                    "data": base64.standard_b64encode(image.data).decode("ascii"),
                },
            },
            {"type": "text", "text": context or "No field context was given."},
        ]
        return parse_structured(
            system, [{"role": "user", "content": content}], DiagnosisAssessment
        )
