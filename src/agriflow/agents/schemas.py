"""Structured outputs: the shapes Claude must return, as Pydantic models.

Claude's reply is validated against these models before the app uses it.
"""

from typing import Literal

from pydantic import BaseModel, Field


class FieldRecommendation(BaseModel):
    """A recommendation for one field. Every claim should rest on the data given."""

    summary: str = Field(description="One or two sentences the farmer can act on.")
    urgency: Literal["low", "medium", "high"] = Field(
        description="How soon the farmer should act."
    )
    actions: list[str] = Field(description="Up to five concrete actions, in order.")
    confidence: Literal["low", "medium", "high"] = Field(
        description="low when important data is missing."
    )
    data_gaps: list[str] = Field(
        default_factory=list, description="Data that was missing and would change the advice."
    )


class AgentAnswer(BaseModel):
    """The result of a tool-using question."""

    text: str
    tools_used: list[str] = Field(default_factory=list)
    stop_reason: str
