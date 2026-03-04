from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.chat.repository import ChatRepository
from backend.reports.pdf import (
    ConversationNotFoundError,
    EmptyConversationError,
    build_conversation_report_snapshot,
    render_conversation_pdf,
)


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(min_length=1, max_length=128)


def build_router(repository: ChatRepository) -> APIRouter:
    router = APIRouter(prefix="/api/exports", tags=["exports"])

    @router.post("")
    async def export_conversation_pdf(body: dict[str, object]) -> Response:
        try:
            payload = ExportRequest.model_validate(body)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc

        try:
            snapshot = build_conversation_report_snapshot(
                repository=repository,
                conversation_id=payload.conversation_id,
            )
            pdf_bytes = render_conversation_pdf(snapshot)
        except ConversationNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Conversation not found.") from exc
        except EmptyConversationError as exc:
            raise HTTPException(status_code=400, detail="Conversation has no messages to export.") from exc
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail="Export failed. Please try again.") from exc

        safe_conversation_id = re.sub(r"[^a-zA-Z0-9_-]+", "-", payload.conversation_id).strip("-") or "conversation"
        filename = f"{safe_conversation_id}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return router
