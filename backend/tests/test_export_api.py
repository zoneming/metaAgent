from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_export_api_returns_pdf_attachment_with_deterministic_sections() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)
    repository = app.state.repository

    conversation_id = repository.create_conversation("conv-export-1")
    repository.append_message(
        conversation_id=conversation_id,
        role="user",
        content="Compare model options.",
        run_id="run-1",
    )
    repository.append_message(
        conversation_id=conversation_id,
        role="assistant",
        content=(
            "Option A is faster, Option B is cheaper.\n\n"
            "Sources:\n"
            "[1] Product Docs p.3\n"
            "[2] Benchmark Notes p.1"
        ),
        run_id="run-1",
    )
    repository.append_event(
        conversation_id=conversation_id,
        run_id="run-1",
        event_type="plan_ready",
        payload={
            "type": "plan_ready",
            "run_id": "run-1",
            "conversation_id": conversation_id,
            "steps": [
                {"step_id": "step-1", "agent_role": "planner", "goal": "Collect options", "tool_hints": []},
                {"step_id": "step-2", "agent_role": "assistant", "goal": "Summarize tradeoffs", "tool_hints": []},
            ],
        },
    )
    repository.append_event(
        conversation_id=conversation_id,
        run_id="run-1",
        event_type="evaluation_completed",
        payload={
            "type": "evaluation_completed",
            "run_id": "run-1",
            "conversation_id": conversation_id,
            "available": True,
            "score": 0.91,
            "confidence": 0.86,
            "band": "strong",
            "rationale": "Evidence covered both options.",
            "subscores": {"grounding": 0.9, "completeness": 0.92},
            "error_code": None,
        },
    )

    response = client.post("/api/exports", json={"conversation_id": conversation_id})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert "attachment;" in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF-1.4")

    body = response.content.decode("latin-1")
    transcript_index = body.index("Transcript")
    citations_index = body.index("Citations")
    plan_index = body.index("Plan Summary")
    evaluation_index = body.index("Evaluation Summary")
    assert transcript_index < citations_index < plan_index < evaluation_index
    assert "Compare model options." in body
    assert "Option A is faster, Option B is cheaper." in body
    assert "[1] Product Docs p.3" in body
    assert "score: 0.91" in body


def test_export_api_returns_not_found_for_unknown_conversation() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)

    response = client.post("/api/exports", json={"conversation_id": "missing-conversation"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Conversation not found."}


def test_export_api_returns_safe_error_for_empty_conversation() -> None:
    app = create_app(db_path=":memory:")
    client = TestClient(app)
    app.state.repository.create_conversation("conv-empty")

    response = client.post("/api/exports", json={"conversation_id": "conv-empty"})

    assert response.status_code == 400
    assert response.json() == {"detail": "Conversation has no messages to export."}
