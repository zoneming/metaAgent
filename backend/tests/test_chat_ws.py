import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.events.schema import SERVER_EVENT_ADAPTER


class ChatWebSocketTests(unittest.TestCase):
    def test_plan_ready_emits_before_step_running(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            initial = ws.receive_json(timeout=1.0)
            self.assertEqual(initial["type"], "conversation")

            ws.send_json({"type": "send", "content": "show me a plan"})
            ack_event = ws.receive_json(timeout=1.0)
            run_id = ack_event["run_id"]
            conversation_id = ack_event["conversation_id"]

            events = []
            while True:
                event = ws.receive_json(timeout=1.0)
                SERVER_EVENT_ADAPTER.validate_python(event)
                if event.get("run_id") == run_id:
                    events.append(event)
                if event["type"] == "done":
                    break

            indexed_types = [event["type"] for event in events]
            plan_ready_index = indexed_types.index("plan_ready")
            running_index = next(
                index
                for index, event in enumerate(events)
                if event["type"] == "plan_step_status" and event["status"] == "running"
            )
            self.assertLess(plan_ready_index, running_index)

            plan_ready_events = [event for event in events if event["type"] == "plan_ready"]
            self.assertEqual(len(plan_ready_events), 1)
            plan_ready = plan_ready_events[0]
            self.assertEqual(plan_ready["run_id"], run_id)
            self.assertEqual(plan_ready["conversation_id"], conversation_id)
            self.assertGreaterEqual(len(plan_ready["steps"]), 1)
            self.assertIn("step_id", plan_ready["steps"][0])
            self.assertIn("agent_role", plan_ready["steps"][0])

    def test_plan_step_status_includes_required_fields_and_transitions(self) -> None:
        app = create_app(db_path=":memory:")

        with TestClient(app).websocket_connect("/ws/chat") as ws:
            initial = ws.receive_json(timeout=1.0)
            self.assertEqual(initial["type"], "conversation")

            ws.send_json({"type": "send", "content": "step status check"})
            ack_event = ws.receive_json(timeout=1.0)
            run_id = ack_event["run_id"]
            conversation_id = ack_event["conversation_id"]

            events = []
            while True:
                event = ws.receive_json(timeout=1.0)
                SERVER_EVENT_ADAPTER.validate_python(event)
                if event.get("run_id") == run_id:
                    events.append(event)
                if event["type"] == "done":
                    break

            step_status_events = [event for event in events if event["type"] == "plan_step_status"]
            self.assertGreaterEqual(len(step_status_events), 3)

            for event in step_status_events:
                self.assertEqual(event["run_id"], run_id)
                self.assertEqual(event["conversation_id"], conversation_id)
                self.assertIn(event["status"], {"queued", "running", "completed", "failed"})
                self.assertTrue(event["step_id"])
                self.assertTrue(event["agent_role"])

            step_one_statuses = [
                event["status"]
                for event in step_status_events
                if event["step_id"] == "step-1" and event["agent_role"] == "assistant"
            ]
            self.assertIn("queued", step_one_statuses)
            self.assertIn("running", step_one_statuses)
            self.assertIn("completed", step_one_statuses)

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
            self.assertEqual(events[-1]["type"], "done")
            lifecycle_events = [event for event in events if event["type"] == "step_completed"]
            self.assertGreaterEqual(len(lifecycle_events), 1)
            self.assertLess(
                events.index(lifecycle_events[-1]),
                len(events) - 1,
            )
            token_events = [event for event in events if event["type"] == "token"]
            self.assertGreaterEqual(len(token_events), 1)
            self.assertEqual(
                [event["token"] for event in token_events],
                ["Echo:", "one", "two"],
            )
            self.assertTrue(all(event["run_id"] == run_id for event in events))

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

    def test_persists_messages_and_events(self) -> None:
        with TemporaryDirectory() as temp_dir:
            db_path = str(Path(temp_dir) / "chat.db")
            app = create_app(db_path=db_path)

            with TestClient(app).websocket_connect("/ws/chat") as ws:
                initial = ws.receive_json(timeout=1.0)
                conversation_id = initial["conversation_id"]

                ws.send_json({"type": "send", "content": "hello persistence"})
                ack_event = ws.receive_json(timeout=1.0)

                while True:
                    event = ws.receive_json(timeout=1.0)
                    if event["type"] == "done":
                        break

            restarted_app = create_app(db_path=db_path)
            messages = restarted_app.state.repository.list_messages(conversation_id)
            events = restarted_app.state.repository.list_events(conversation_id)

            self.assertGreaterEqual(len(messages), 2)
            self.assertEqual(messages[0]["role"], "user")
            self.assertEqual(messages[0]["content"], "hello persistence")
            self.assertEqual(messages[1]["role"], "assistant")
            self.assertTrue(messages[1]["content"])

            event_types = [entry["event_type"] for entry in events]
            self.assertIn("ack", event_types)
            self.assertIn("step_started", event_types)
            self.assertIn("token", event_types)
            self.assertIn("step_completed", event_types)
            self.assertIn("done", event_types)
            self.assertTrue(any(entry["run_id"] == ack_event["run_id"] for entry in events))
            self.assertLess(event_types.index("ack"), event_types.index("done"))


if __name__ == "__main__":
    unittest.main()
