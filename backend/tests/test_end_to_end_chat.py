from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.llm.client import LLMClient, RateLimitLLMError, RetryingLLMClient, TransientLLMError


class ScriptedLLMTransport(LLMClient):
    def __init__(self, scripted: list[object]) -> None:
        self._scripted = list(scripted)
        self.calls = 0

    def complete_json(self, prompt: str, model: str, fallback_models: list[str] | None = None):
        self.calls += 1
        if not self._scripted:
            raise AssertionError("No scripted response available")

        next_item = self._scripted.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return next_item


class EndToEndChatTests(unittest.TestCase):
    def _send_and_collect_assistant_text(self, ws, content: str) -> str:
        ws.send_json({"type": "send", "content": content})
        ack = ws.receive_json(timeout=1.0)
        self.assertEqual(ack["type"], "ack")
        run_id = ack["run_id"]

        tokens: list[str] = []
        while True:
            event = ws.receive_json(timeout=1.0)
            if event.get("run_id") != run_id:
                continue
            if event["type"] == "token":
                tokens.append(event["token"])
            if event["type"] == "done":
                break

        return " ".join(tokens)

    def _send_and_collect_error(self, ws, content: str) -> dict:
        ws.send_json({"type": "send", "content": content})
        ack = ws.receive_json(timeout=1.0)
        self.assertEqual(ack["type"], "ack")
        run_id = ack["run_id"]

        while True:
            event = ws.receive_json(timeout=1.0)
            if event.get("run_id") != run_id:
                continue
            if event["type"] == "error":
                return event

    def test_follow_up_uses_prior_context(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            initial = ws.receive_json(timeout=1.0)
            self.assertEqual(initial["type"], "conversation")

            first_reply = self._send_and_collect_assistant_text(ws, "alpha context")
            self.assertTrue(first_reply)

            second_reply = self._send_and_collect_assistant_text(ws, "what did I just say?")
            self.assertIn("alpha context", second_reply.lower())

    def test_transient_errors_retry_then_succeed(self) -> None:
        delays: list[float] = []
        scripted = ScriptedLLMTransport(
            scripted=[
                TransientLLMError("timeout"),
                TransientLLMError("temporary overload"),
                {"task_type": "general", "confidence": 0.8},
                {
                    "steps": [
                        {
                            "step_id": "step-1",
                            "agent_role": "assistant",
                            "goal": "Respond",
                            "tool_hints": [],
                        }
                    ]
                },
            ]
        )
        llm_client = RetryingLLMClient(
            transport=scripted,
            max_attempts=4,
            base_delay_seconds=0.1,
            max_delay_seconds=1.0,
            sleep=lambda delay: delays.append(delay),
            jitter_factor=0.0,
        )
        app = create_app(db_path=":memory:", llm_client=llm_client)

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            ws.receive_json(timeout=1.0)
            reply = self._send_and_collect_assistant_text(ws, "retry this")

        self.assertTrue(reply)
        self.assertEqual(scripted.calls, 4)
        self.assertEqual(delays, [0.1, 0.2])

    def test_rate_limit_errors_are_normalized_with_retry_after(self) -> None:
        scripted = ScriptedLLMTransport(scripted=[RateLimitLLMError("provider 429", retry_after_sec=12)])
        llm_client = RetryingLLMClient(
            transport=scripted,
            max_attempts=1,
            base_delay_seconds=0.0,
            sleep=lambda _: None,
            jitter_factor=0.0,
        )
        app = create_app(db_path=":memory:", llm_client=llm_client)

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            ws.receive_json(timeout=1.0)
            error_event = self._send_and_collect_error(ws, "trigger rate limit")

        self.assertEqual(error_event.get("code"), "rate_limited")
        self.assertEqual(error_event.get("retry_after_sec"), 12)
        self.assertIn("try again", error_event["message"].lower())

    def test_internal_errors_are_redacted(self) -> None:
        scripted = ScriptedLLMTransport(scripted=[RuntimeError("secret stack trace detail")])
        app = create_app(db_path=":memory:", llm_client=scripted)

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            ws.receive_json(timeout=1.0)
            error_event = self._send_and_collect_error(ws, "trigger internal")

        self.assertEqual(error_event.get("code"), "internal_error")
        self.assertIsNotNone(error_event.get("trace_id"))
        self.assertNotIn("secret stack", error_event["message"].lower())


if __name__ == "__main__":
    unittest.main()
