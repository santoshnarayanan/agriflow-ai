"""Domain shapes for the knowledge base. Pure data, no database code."""

from uuid import UUID

from pydantic import BaseModel, Field


class SearchHit(BaseModel):
    """A passage that matched a question, with how closely it matched (1.0 is identical)."""

    id: UUID
    document_title: str
    page: int
    text: str
    similarity: float = Field(ge=-1.0, le=1.0)


class DocumentSummary(BaseModel):
    title: str
    passages: int
    pages: int
