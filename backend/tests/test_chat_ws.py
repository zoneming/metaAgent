import unittest

from fastapi.testclient import TestClient

from backend.app.main import create_app


class ChatWebSocketTests(unittest.TestCase):
    def test_cancel_stops_stream(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            ws.send_json({"type": "send", "content": "one two three four five six"})

            ack_event = ws.receive_json(timeout=1.0)
            run_id = ack_event["run_id"]
            self.assertEqual(ack_event["type"], "ack")
            self.assertTrue(run_id)

            ws.send_json({"type": "cancel", "run_id": run_id})

            seen_cancelled = False
            for _ in range(20):
                event = ws.receive_json(timeout=1.0)
                if event["type"] == "cancelled":
                    seen_cancelled = True
                    break
            self.assertTrue(seen_cancelled, "cancelled event was not emitted")

            with self.assertRaises(TimeoutError):
                while True:
                    event = ws.receive_json(timeout=0.05)
                    self.assertNotEqual(event["type"], "token")


if __name__ == "__main__":
    unittest.main()
