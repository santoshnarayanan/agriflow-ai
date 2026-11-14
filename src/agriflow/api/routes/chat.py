"""Chat endpoint: streams the agronomist's reply as plain text.

The client sends the conversation so far (the server keeps no chat state), and reads
the response piece by piece as Claude writes it.
"""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from agriflow.api.deps import ChatServiceDep
from agriflow.claude.client import stream_reply

router = APIRouter(prefix="/chat", tags=["chat"])

MAX_MESSAGE_CHARS = 4000
MAX_MESSAGES = 20


class ChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    farm_id: UUID | None = None
    messages: list[ChatTurn] = Field(min_length=1, max_length=MAX_MESSAGES)


@router.post("/stream")
def chat_stream(body: ChatIn, service: ChatServiceDep) -> StreamingResponse:
    # Validate and build the prompt first, so a bad farm id returns a normal 404/422
    # instead of failing halfway through the stream.
    system, history = service.prepare(body.farm_id, [m.model_dump() for m in body.messages])
    return StreamingResponse(
        stream_reply(system, history),
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
