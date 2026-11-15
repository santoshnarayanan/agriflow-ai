"""Knowledge base endpoints: add documents, list them, and ask questions answered from them."""

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from agriflow.api.deps import KnowledgeDep
from agriflow.documents.validation import MAX_PDF_BYTES, check_pdf
from agriflow.domain.knowledge import DocumentSummary
from agriflow.knowledge.schemas import KnowledgeAnswer

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


class QuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1000)


@router.post("/documents", response_model=DocumentSummary, status_code=201)
def add_document(
    service: KnowledgeDep,
    pdf: Annotated[UploadFile, File(description="A PDF up to 10 MB with a text layer")],
    title: Annotated[str | None, Form(max_length=200)] = None,
) -> DocumentSummary:
    data = check_pdf(pdf.file.read(MAX_PDF_BYTES + 1))
    return service.add_document(data, title or pdf.filename or "Untitled document")


@router.get("/documents", response_model=list[DocumentSummary])
def list_documents(service: KnowledgeDep) -> list[DocumentSummary]:
    return service.list_documents()


@router.post("/ask", response_model=KnowledgeAnswer)
def ask(body: QuestionIn, service: KnowledgeDep) -> KnowledgeAnswer:
    return service.answer(body.question)
