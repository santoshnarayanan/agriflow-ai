"""Phase 6 endpoints: the tool-using farm assistant and field recommendations."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agriflow.agents.farm_agent import FarmAgent
from agriflow.agents.schemas import AgentAnswer, FieldRecommendation
from agriflow.api.deps import AgentDep, BatchAnswerDep, RecommendationDep
from agriflow.domain.batch_answer import BatchAnswerView

router = APIRouter(tags=["agent"])


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1000)
    farm_id: UUID | None = None


@router.post("/agent/ask", response_model=AgentAnswer)
def ask(body: AskIn, executor: AgentDep) -> AgentAnswer:
    return FarmAgent(executor).answer(body.question, body.farm_id)


@router.post("/fields/{field_id}/recommendation", response_model=FieldRecommendation)
def recommend(field_id: UUID, service: RecommendationDep) -> FieldRecommendation:
    return service.for_field(field_id)


@router.get("/fields/{field_id}/batch-answer", response_model=BatchAnswerView)
def latest_batch_answer(field_id: UUID, service: BatchAnswerDep) -> BatchAnswerView:
    """The newest saved nightly-batch answer for a field. Nothing is sent to Claude."""
    view = service.latest_for_field(field_id)
    if view is None:
        raise HTTPException(status_code=404, detail="No saved batch answer for this field yet.")
    return view
