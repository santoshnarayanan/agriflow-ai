"""Dependencies: one database session per request, and services built from it."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from agriflow.agents.tools import ToolExecutor
from agriflow.db.session import get_session
from agriflow.repositories.batch_answer_repository import BatchAnswerRepository
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.repositories.knowledge_repository import KnowledgeRepository
from agriflow.repositories.reading_repository import ReadingRepository
from agriflow.services.batch_answer_service import BatchAnswerService
from agriflow.services.chat_service import ChatService
from agriflow.services.crop_service import CropService
from agriflow.services.diagnosis_service import DiagnosisService
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService
from agriflow.services.knowledge_service import KnowledgeService
from agriflow.services.reading_service import ReadingService
from agriflow.services.recommendation_service import RecommendationService


def db_session() -> Iterator[Session]:
    yield from get_session()


def farm_service(session: Annotated[Session, Depends(db_session)]) -> FarmService:
    return FarmService(FarmRepository(session))


def field_service(session: Annotated[Session, Depends(db_session)]) -> FieldService:
    return FieldService(FarmRepository(session), FieldRepository(session))


def crop_service(session: Annotated[Session, Depends(db_session)]) -> CropService:
    return CropService(FieldRepository(session), CropRepository(session))


def chat_service(
    farms: Annotated[FarmService, Depends(farm_service)],
    fields: Annotated[FieldService, Depends(field_service)],
    crops: Annotated[CropService, Depends(crop_service)],
) -> ChatService:
    return ChatService(farms, fields, crops)


def knowledge_service(session: Annotated[Session, Depends(db_session)]) -> KnowledgeService:
    return KnowledgeService(KnowledgeRepository(session))


def reading_service(
    session: Annotated[Session, Depends(db_session)],
    fields: Annotated[FieldService, Depends(field_service)],
    farms: Annotated[FarmService, Depends(farm_service)],
) -> ReadingService:
    return ReadingService(fields, farms, ReadingRepository(session))


def tool_executor(
    farms: Annotated[FarmService, Depends(farm_service)],
    fields: Annotated[FieldService, Depends(field_service)],
    crops: Annotated[CropService, Depends(crop_service)],
    knowledge: Annotated[KnowledgeService, Depends(knowledge_service)],
    readings: Annotated[ReadingService, Depends(reading_service)],
) -> ToolExecutor:
    return ToolExecutor(farms, fields, crops, knowledge, readings)


def recommendation_service(
    fields: Annotated[FieldService, Depends(field_service)],
    crops: Annotated[CropService, Depends(crop_service)],
) -> RecommendationService:
    return RecommendationService(fields, crops)


def diagnosis_service(
    fields: Annotated[FieldService, Depends(field_service)],
    crops: Annotated[CropService, Depends(crop_service)],
) -> DiagnosisService:
    return DiagnosisService(fields, crops)


AgentDep = Annotated[ToolExecutor, Depends(tool_executor)]
KnowledgeDep = Annotated[KnowledgeService, Depends(knowledge_service)]
DiagnosisDep = Annotated[DiagnosisService, Depends(diagnosis_service)]
RecommendationDep = Annotated[RecommendationService, Depends(recommendation_service)]


def batch_answer_service(
    session: Annotated[Session, Depends(db_session)],
    recommendations: Annotated[RecommendationService, Depends(recommendation_service)],
) -> BatchAnswerService:
    return BatchAnswerService(BatchAnswerRepository(session), recommendations)


BatchAnswerDep = Annotated[BatchAnswerService, Depends(batch_answer_service)]
FarmServiceDep = Annotated[FarmService, Depends(farm_service)]
ChatServiceDep = Annotated[ChatService, Depends(chat_service)]
FieldServiceDep = Annotated[FieldService, Depends(field_service)]
CropServiceDep = Annotated[CropService, Depends(crop_service)]
ReadingServiceDep = Annotated[ReadingService, Depends(reading_service)]
