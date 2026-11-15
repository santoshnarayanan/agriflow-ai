"""Phase 7 endpoints: crop photo diagnosis and soil report questions.

Uploads are read with a size limit, then checked by their contents before Claude sees them.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, UploadFile

from agriflow.api.deps import DiagnosisDep
from agriflow.documents.schemas import DiagnosisAssessment, SoilReportAnswer
from agriflow.documents.validation import MAX_IMAGE_BYTES, MAX_PDF_BYTES, check_image, check_pdf
from agriflow.services.soil_report_service import SoilReportService

router = APIRouter(tags=["documents"])


@router.post("/diagnoses", response_model=DiagnosisAssessment)
def diagnose(
    service: DiagnosisDep,
    image: Annotated[UploadFile, File(description="JPEG, PNG or WebP, up to 5 MB")],
    field_id: Annotated[UUID | None, Form()] = None,
) -> DiagnosisAssessment:
    checked = check_image(image.file.read(MAX_IMAGE_BYTES + 1))
    return service.diagnose(checked, field_id)


@router.post("/soil-reports/ask", response_model=SoilReportAnswer)
def ask_soil_report(
    pdf: Annotated[UploadFile, File(description="A PDF up to 10 MB")],
    question: Annotated[str, Form(min_length=1, max_length=1000)],
) -> SoilReportAnswer:
    data = check_pdf(pdf.file.read(MAX_PDF_BYTES + 1))
    return SoilReportService().ask(data, question, title=pdf.filename or "Soil report")
