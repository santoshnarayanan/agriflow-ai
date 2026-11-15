"""Response shapes for knowledge-base answers."""

from pydantic import BaseModel, Field


class SourceRef(BaseModel):
    """Where a passage came from. Shown to the user so they can check the original."""

    document: str
    page: int
    quote: str = Field(description="The start of the passage that was used.")


class KnowledgeAnswer(BaseModel):
    answer: str
    sources: list[SourceRef] = Field(default_factory=list)
    found: bool = Field(description="False when no passage was relevant enough to answer.")
