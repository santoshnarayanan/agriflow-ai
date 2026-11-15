"""Structured outputs for Phase 7."""

from typing import Literal

from pydantic import BaseModel, Field


class DiagnosisAssessment(BaseModel):
    """What the photo suggests. It is a starting point for an expert, not a diagnosis."""

    summary: str = Field(description="What the photo shows, in one or two sentences.")
    likely_issues: list[str] = Field(description="Possible problems, most likely first.")
    confidence: Literal["low", "medium", "high"] = Field(
        description="low when the photo is unclear or the cause could be several things."
    )
    recommended_steps: list[str] = Field(description="Safe next steps for the farmer.")
    photo_limitations: list[str] = Field(
        default_factory=list, description="What the photo cannot show, such as roots or the whole plant."
    )
    seek_expert: bool = Field(description="True when a local agronomist should look at the crop.")


class SourceCitation(BaseModel):
    quote: str
    document: str | None
    page: int


class SoilReportAnswer(BaseModel):
    answer: str
    citations: list[SourceCitation] = Field(default_factory=list)
    stop_reason: str
