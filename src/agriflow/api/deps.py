"""Dependencies: one database session per request, and services built from it."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from agriflow.db.session import get_session
from agriflow.repositories.crop_repository import CropRepository
from agriflow.repositories.farm_repository import FarmRepository
from agriflow.repositories.field_repository import FieldRepository
from agriflow.services.chat_service import ChatService
from agriflow.services.crop_service import CropService
from agriflow.services.farm_service import FarmService
from agriflow.services.field_service import FieldService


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


FarmServiceDep = Annotated[FarmService, Depends(farm_service)]
ChatServiceDep = Annotated[ChatService, Depends(chat_service)]
FieldServiceDep = Annotated[FieldService, Depends(field_service)]
CropServiceDep = Annotated[CropService, Depends(crop_service)]
