from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from backend.app.main import create_app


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

    def test_follow_up_uses_prior_context(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            initial = ws.receive_json(timeout=1.0)
            self.assertEqual(initial["type"], "conversation")

            first_reply = self._send_and_collect_assistant_text(ws, "alpha context")
            self.assertTrue(first_reply)

            second_reply = self._send_and_collect_assistant_text(ws, "what did I just say?")
            self.assertIn("alpha context", second_reply.lower())


if __name__ == "__main__":
    unittest.main()
