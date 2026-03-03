from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.chat.repository import ChatRepository, FeedbackRecord

FeedbackType = Literal[
    "source_unreliable",
    "answer_incorrect",
    "missed_user_constraint",
    "good_result",
]


class FeedbackCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(min_length=1, max_length=128)
    run_id: str | None = Field(default=None, min_length=1, max_length=128)
    feedback_type: FeedbackType
    note: str | None = Field(default=None, max_length=1000)
    source_url: str | None = Field(default=None, max_length=2000)


class FeedbackWindowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(min_length=1, max_length=128)
    limit: int = Field(default=20, ge=1, le=100)


def _serialize_feedback(record: FeedbackRecord) -> dict[str, object]:
    return {
        "feedback_id": record.id,
        "conversation_id": record.conversation_id,
        "run_id": record.run_id,
        "feedback_type": record.feedback_type,
        "note": record.note,
        "source_url": record.source_url,
        "source_domain": record.source_domain,
        "created_at": record.created_at,
    }


def build_router(repository: ChatRepository) -> APIRouter:
    router = APIRouter(prefix="/api/feedback", tags=["feedback"])

    @router.post("", status_code=201)
    async def create_feedback(body: dict[str, object]) -> dict[str, object]:
        try:
            payload = FeedbackCreateRequest.model_validate(body)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc

        record = repository.append_feedback(
            conversation_id=payload.conversation_id,
            run_id=payload.run_id,
            feedback_type=payload.feedback_type,
            note=payload.note,
            source_url=payload.source_url,
        )
        return _serialize_feedback(record)

    @router.post("/window")
    async def list_feedback_window(body: dict[str, object]) -> dict[str, object]:
        try:
            payload = FeedbackWindowRequest.model_validate(body)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc

        items = repository.list_feedback_window(conversation_id=payload.conversation_id, limit=payload.limit)
        return {
            "conversation_id": payload.conversation_id,
            "items": [_serialize_feedback(record) for record in items],
        }

    return router
