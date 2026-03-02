from __future__ import annotations

import os
import tempfile
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.chat.repository import ChatRepository
from backend.chat.session_manager import SessionManager
from backend.events.schema import DocumentDetachedEvent, UploadStatusEvent, serialize_server_event
from backend.knowledge.ingest import KnowledgeIngestService

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
UPLOAD_FAILED_MESSAGE = "Upload failed. Please try again."


class DetachRequest(BaseModel):
    conversation_id: str


def build_router(
    session_manager: SessionManager,
    repository: ChatRepository,
    ingest_service: KnowledgeIngestService,
) -> APIRouter:
    router = APIRouter(prefix="/api/uploads", tags=["uploads"])

    async def emit_upload_status(event: UploadStatusEvent | DocumentDetachedEvent) -> None:
        payload = serialize_server_event(event)
        repository.append_event(
            conversation_id=event.conversation_id,
            run_id=None,
            event_type=event.type,
            payload=payload,
        )
        await session_manager.broadcast(event.conversation_id, payload)

    @router.post("", status_code=202)
    async def upload_pdf(
        conversation_id: str = Form(...),
        file: UploadFile = File(...),
    ) -> dict[str, str]:
        repository.create_conversation(conversation_id)
        filename = file.filename or "document.pdf"
        content_type = file.content_type or ""
        is_pdf_name = filename.lower().endswith(".pdf")
        if content_type != "application/pdf" and not is_pdf_name:
            raise HTTPException(status_code=400, detail="Only PDF uploads are supported.")

        file_bytes = await file.read()
        if len(file_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="PDF is too large. Maximum size is 10MB.")

        document_id = uuid4().hex
        temp_path: str | None = None

        await emit_upload_status(
            UploadStatusEvent(
                conversation_id=conversation_id,
                document_id=document_id,
                filename=filename,
                status="uploading",
            )
        )

        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
                temp_file.write(file_bytes)
                temp_path = temp_file.name

            await emit_upload_status(
                UploadStatusEvent(
                    conversation_id=conversation_id,
                    document_id=document_id,
                    filename=filename,
                    status="processing",
                )
            )

            with open(temp_path, "rb") as persisted_file:
                persisted_bytes = persisted_file.read()

            ingest_service.ingest_pdf(
                conversation_id=conversation_id,
                filename=filename,
                pdf_bytes=persisted_bytes,
                document_id=document_id,
            )
        except HTTPException:
            raise
        except Exception:  # noqa: BLE001
            await emit_upload_status(
                UploadStatusEvent(
                    conversation_id=conversation_id,
                    document_id=document_id,
                    filename=filename,
                    status="failed",
                    message=UPLOAD_FAILED_MESSAGE,
                )
            )
            raise HTTPException(status_code=500, detail=UPLOAD_FAILED_MESSAGE)
        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

        await emit_upload_status(
            UploadStatusEvent(
                conversation_id=conversation_id,
                document_id=document_id,
                filename=filename,
                status="ready",
            )
        )

        return {
            "conversation_id": conversation_id,
            "document_id": document_id,
            "filename": filename,
            "status": "ready",
        }

    @router.post("/{document_id}/detach")
    async def detach_document(document_id: str, body: DetachRequest) -> dict[str, object]:
        documents = repository.list_conversation_documents(body.conversation_id, active_only=False)
        filename_by_id = {document.document_id: document.filename for document in documents}
        if document_id not in filename_by_id:
            raise HTTPException(status_code=404, detail="Document not found for this conversation.")

        detached = repository.detach_conversation_document(body.conversation_id, document_id)
        if detached:
            await emit_upload_status(
                DocumentDetachedEvent(
                    conversation_id=body.conversation_id,
                    document_id=document_id,
                    filename=filename_by_id[document_id],
                )
            )

        return {"detached": detached, "document_id": document_id}

    return router
