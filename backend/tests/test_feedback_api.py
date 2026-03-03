from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_feedback_api_persists_typed_feedback_and_returns_record_identity() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)

    payload = {
        "conversation_id": "conv-feedback-1",
        "run_id": "run-1",
        "feedback_type": "source_unreliable",
        "note": "This source appears outdated for the claim.",
        "source_url": "https://example.com/article",
    }
    response = client.post("/api/feedback", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert isinstance(data["feedback_id"], int)
    assert data["feedback_id"] > 0
    assert data["conversation_id"] == payload["conversation_id"]
    assert data["run_id"] == payload["run_id"]
    assert data["feedback_type"] == payload["feedback_type"]
    assert data["created_at"]


def test_feedback_api_rejects_unknown_feedback_type() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)

    response = client.post(
        "/api/feedback",
        json={
            "conversation_id": "conv-feedback-1",
            "run_id": "run-1",
            "feedback_type": "totally_wrong_type",
        },
    )

    assert response.status_code == 422


def test_feedback_api_lists_recent_window_scoped_to_conversation() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)

    client.post(
        "/api/feedback",
        json={
            "conversation_id": "conv-A",
            "run_id": "run-A1",
            "feedback_type": "answer_incorrect",
        },
    )
    client.post(
        "/api/feedback",
        json={
            "conversation_id": "conv-B",
            "run_id": "run-B1",
            "feedback_type": "good_result",
        },
    )
    client.post(
        "/api/feedback",
        json={
            "conversation_id": "conv-A",
            "run_id": "run-A2",
            "feedback_type": "missed_user_constraint",
        },
    )

    response = client.post(
        "/api/feedback/window",
        json={"conversation_id": "conv-A", "limit": 10},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["conversation_id"] == "conv-A"
    assert len(payload["items"]) == 2
    assert [item["run_id"] for item in payload["items"]] == ["run-A1", "run-A2"]
    assert [item["feedback_type"] for item in payload["items"]] == [
        "answer_incorrect",
        "missed_user_constraint",
    ]
