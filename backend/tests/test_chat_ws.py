import unittest

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.events.schema import SERVER_EVENT_ADAPTER


class ChatWebSocketTests(unittest.TestCase):
    def test_send_stream_emits_typed_lifecycle_events(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            initial = ws.receive_json(timeout=1.0)
            SERVER_EVENT_ADAPTER.validate_python(initial)
            self.assertEqual(initial["type"], "conversation")
            conversation_id = initial["conversation_id"]

            ws.send_json({"type": "send", "content": "one two"})

            ack_event = ws.receive_json(timeout=1.0)
            SERVER_EVENT_ADAPTER.validate_python(ack_event)
            self.assertEqual(ack_event["type"], "ack")
            run_id = ack_event["run_id"]
            self.assertEqual(ack_event["conversation_id"], conversation_id)

            events = []
            while True:
                event = ws.receive_json(timeout=1.0)
                SERVER_EVENT_ADAPTER.validate_python(event)
                self.assertEqual(event["v"], "1.0")
                if event.get("run_id") == run_id:
                    events.append(event)
                if event["type"] == "done":
                    break

            self.assertGreaterEqual(len(events), 4)
            self.assertEqual(events[0]["type"], "step_started")
            self.assertEqual(events[-2]["type"], "step_completed")
            self.assertEqual(events[-1]["type"], "done")
            token_events = [event for event in events if event["type"] == "token"]
            self.assertGreaterEqual(len(token_events), 1)

    def test_cancel_stops_stream(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            initial = ws.receive_json(timeout=1.0)
            self.assertEqual(initial["type"], "conversation")
            ws.send_json({"type": "send", "content": "one two three four five six"})

            ack_event = ws.receive_json(timeout=1.0)
            run_id = ack_event["run_id"]
            conversation_id = ack_event["conversation_id"]
            self.assertEqual(ack_event["type"], "ack")
            self.assertTrue(run_id)

            ws.send_json({"type": "cancel", "run_id": run_id})

            seen_cancelled = False
            for _ in range(20):
                event = ws.receive_json(timeout=1.0)
                if event["type"] == "cancelled":
                    self.assertEqual(event["run_id"], run_id)
                    self.assertEqual(event["conversation_id"], conversation_id)
                    seen_cancelled = True
                    break
            self.assertTrue(seen_cancelled, "cancelled event was not emitted")

            with self.assertRaises(TimeoutError):
                while True:
                    event = ws.receive_json(timeout=0.05)
                    self.assertNotEqual(event["type"], "token")

    def test_new_conversation_resets_default_conversation(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            initial = ws.receive_json(timeout=1.0)
            first_conversation_id = initial["conversation_id"]

            ws.send_json({"type": "new_conversation"})
            second_event = ws.receive_json(timeout=1.0)
            self.assertEqual(second_event["type"], "conversation")
            second_conversation_id = second_event["conversation_id"]
            self.assertNotEqual(first_conversation_id, second_conversation_id)

            ws.send_json({"type": "send", "content": "ping"})
            ack_event = ws.receive_json(timeout=1.0)
            self.assertEqual(ack_event["type"], "ack")
            self.assertEqual(ack_event["conversation_id"], second_conversation_id)


if __name__ == "__main__":
    unittest.main()
