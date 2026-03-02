from __future__ import annotations

import io
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_upload_pdf_emits_lifecycle_events_and_returns_document_metadata() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as ws:
        initial = ws.receive_json(timeout=1.0)
        conversation_id = initial["conversation_id"]

        response = client.post(
            "/api/uploads",
            data={"conversation_id": conversation_id},
            files={"file": ("evidence.pdf", io.BytesIO(b"%PDF-1.7\nhello"), "application/pdf")},
        )
        assert response.status_code == 202
        payload = response.json()
        assert payload["conversation_id"] == conversation_id
        assert payload["filename"] == "evidence.pdf"
        assert payload["status"] == "ready"
        assert payload["document_id"]

        upload_events = []
        for _ in range(4):
            event = ws.receive_json(timeout=1.0)
            if event["type"] == "upload_status":
                upload_events.append(event)
                if event["status"] == "ready":
                    break

        assert [event["status"] for event in upload_events] == [
            "uploading",
            "processing",
            "ready",
        ]
        assert all(event["document_id"] == payload["document_id"] for event in upload_events)


def test_non_pdf_upload_returns_readable_validation_error() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)
    response = client.post(
        "/api/uploads",
        data={"conversation_id": "conv-1"},
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "Only PDF uploads are supported."}


def test_upload_failure_emits_failed_event_with_user_safe_message() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as ws:
        initial = ws.receive_json(timeout=1.0)
        conversation_id = initial["conversation_id"]

        with patch(
            "backend.api.uploads.KnowledgeIngestService.ingest_pdf",
            side_effect=RuntimeError("sensitive stack trace detail"),
        ):
            response = client.post(
                "/api/uploads",
                data={"conversation_id": conversation_id},
                files={"file": ("broken.pdf", io.BytesIO(b"%PDF-1.7\nbad"), "application/pdf")},
            )

        assert response.status_code == 500
        assert response.json() == {"detail": "Upload failed. Please try again."}

        failed_event = None
        for _ in range(5):
            event = ws.receive_json(timeout=1.0)
            if event.get("type") == "upload_status" and event.get("status") == "failed":
                failed_event = event
                break

        assert failed_event is not None
        assert failed_event["conversation_id"] == conversation_id
        assert failed_event["filename"] == "broken.pdf"
        assert failed_event["message"] == "Upload failed. Please try again."


def test_detach_endpoint_marks_document_inactive_and_emits_event() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as ws:
        initial = ws.receive_json(timeout=1.0)
        conversation_id = initial["conversation_id"]

        upload_response = client.post(
            "/api/uploads",
            data={"conversation_id": conversation_id},
            files={"file": ("detach-me.pdf", io.BytesIO(b"%PDF-1.7\nhello"), "application/pdf")},
        )
        assert upload_response.status_code == 202
        document_id = upload_response.json()["document_id"]

        for _ in range(5):
            event = ws.receive_json(timeout=1.0)
            if event.get("type") == "upload_status" and event.get("status") == "ready":
                break

        detach_response = client.post(
            f"/api/uploads/{document_id}/detach",
            json={"conversation_id": conversation_id},
        )
        assert detach_response.status_code == 200
        assert detach_response.json() == {"detached": True, "document_id": document_id}

        detached_event = None
        for _ in range(3):
            event = ws.receive_json(timeout=1.0)
            if event.get("type") == "document_detached":
                detached_event = event
                break

        assert detached_event is not None
        assert detached_event["document_id"] == document_id
        assert detached_event["conversation_id"] == conversation_id
