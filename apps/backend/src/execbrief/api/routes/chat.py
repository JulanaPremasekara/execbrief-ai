
import json
import logging
from collections.abc import AsyncGenerator, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol
from uuid import uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from execbrief.api.dependencies import get_chat
from execbrief.api.schemas.requests import ChatRequest
from execbrief.api.schemas.responses import ChartPayload


router = APIRouter()
logger = logging.getLogger(__name__)

SSE_MEDIA_TYPE = "text/event-stream"
SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
}

CHART_EVENT = "chart"
ERROR_EVENT = "error"
DONE_EVENT = "done"
DEFAULT_STREAM_MODE = "mock"

EventPayload = Mapping[str, Any]
StreamEvent = tuple[str, EventPayload]


class ChatStreamUseCase(Protocol):

    def execute(
        self,
        question: str,
        history: list[dict[str, str]],
    ) -> AsyncGenerator[StreamEvent, None]: ...


@dataclass
class SseEnvelope:

    request_id: str = field(default_factory=lambda: str(uuid4()))
    message_id: str = field(default_factory=lambda: str(uuid4()))
    sequence: int = 0

    def encode(self, event_name: str, payload: EventPayload) -> str:
        self.sequence += 1

        event_data = dict(payload)
        event_data["request_id"] = self.request_id
        event_data["message_id"] = self.message_id
        event_data["sequence"] = self.sequence

        data = json.dumps(event_data, allow_nan=False)

        return f"event: {event_name}\ndata: {data}\n\n"


def _history_payload(body: ChatRequest) -> list[dict[str, str]]:
    return [entry.model_dump() for entry in body.history]


def _validated_payload(
    event_name: str,
    payload: EventPayload,
) -> dict[str, Any]:

    if event_name == CHART_EVENT:
        return ChartPayload.model_validate(payload).model_dump()

    return dict(payload)


def _stream_mode(use_case: ChatStreamUseCase) -> str:
    mode = getattr(use_case, "stream_mode", DEFAULT_STREAM_MODE)

    if isinstance(mode, str) and mode:
        return mode

    return DEFAULT_STREAM_MODE


async def _stream_response(
    body: ChatRequest,
    use_case: ChatStreamUseCase,
) -> AsyncGenerator[str, None]:

    envelope = SseEnvelope()
    iterator: AsyncGenerator[StreamEvent, None] | None = None

    try:
        history = _history_payload(body)
        iterator = use_case.execute(body.question, history)

        async for event_name, payload in iterator:
            validated_payload = _validated_payload(event_name, payload)
            yield envelope.encode(event_name, validated_payload)

    except Exception:
        logger.exception("Executive response failed")

        yield envelope.encode(
            ERROR_EVENT,
            {
                "code": "response_failed",
                "message": "Unable to complete response.",
                "retryable": True,
            },
        )

        yield envelope.encode(
            DONE_EVENT,
            {
                "outcome": "error",
                "sources": [],
                "stream_mode": _stream_mode(use_case),
            },
        )

    finally:
        if iterator is not None:
            await iterator.aclose()


@router.post("/api/chat/stream")
async def stream_chat(
    body: ChatRequest,
    use_case: ChatStreamUseCase = Depends(get_chat),
) -> StreamingResponse:

    return StreamingResponse(
        _stream_response(body, use_case),
        media_type=SSE_MEDIA_TYPE,
        headers=SSE_HEADERS,
    )
