from __future__ import annotations

import json
from collections.abc import Mapping
from threading import RLock
from uuid import uuid4

from backend.db.connection import create_sqlite_connection


class ChatRepository:
    def __init__(self, db_path: str) -> None:
        self._connection = create_sqlite_connection(db_path)
        self._lock = RLock()

    def create_conversation(self, conversation_id: str | None = None) -> str:
        identifier = conversation_id or uuid4().hex
        with self._lock, self._connection:
            self._connection.execute(
                "INSERT OR IGNORE INTO conversations(conversation_id) VALUES (?)",
                (identifier,),
            )
        return identifier

    def append_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        run_id: str | None = None,
    ) -> None:
        with self._lock, self._connection:
            self._ensure_conversation(conversation_id)
            self._connection.execute(
                """
                INSERT INTO messages(conversation_id, role, content, run_id)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, role, content, run_id),
            )

    def append_event(
        self,
        conversation_id: str,
        event_type: str,
        payload: Mapping[str, object],
        run_id: str | None = None,
    ) -> None:
        serialized = json.dumps(dict(payload), sort_keys=True)
        with self._lock, self._connection:
            self._ensure_conversation(conversation_id)
            self._connection.execute(
                """
                INSERT INTO events(conversation_id, run_id, event_type, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, run_id, event_type, serialized),
            )

    def list_messages(self, conversation_id: str) -> list[dict[str, object]]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT conversation_id, role, content, run_id, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id ASC
                """,
                (conversation_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_messages_window(self, conversation_id: str, max_messages: int) -> list[dict[str, object]]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT conversation_id, role, content, run_id, created_at
                FROM (
                    SELECT conversation_id, role, content, run_id, created_at, id
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                ) recent
                ORDER BY id ASC
                """,
                (conversation_id, max_messages),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_events(self, conversation_id: str) -> list[dict[str, object]]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT conversation_id, run_id, event_type, payload_json, created_at
                FROM events
                WHERE conversation_id = ?
                ORDER BY id ASC
                """,
                (conversation_id,),
            ).fetchall()
        events = [dict(row) for row in rows]
        for entry in events:
            entry["payload"] = json.loads(str(entry.pop("payload_json")))
        return events

    def _ensure_conversation(self, conversation_id: str) -> None:
        self._connection.execute(
            "INSERT OR IGNORE INTO conversations(conversation_id) VALUES (?)",
            (conversation_id,),
        )
