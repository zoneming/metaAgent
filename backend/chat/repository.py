from __future__ import annotations

import json
from collections.abc import Mapping
from threading import RLock
from uuid import uuid4

from backend.db.connection import create_sqlite_connection
from backend.evaluation.contracts import CriticBand, CriticEvaluation
from backend.knowledge.models import ConversationDocument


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

    def append_run_evaluation(
        self,
        *,
        conversation_id: str,
        run_id: str,
        evaluation: CriticEvaluation,
    ) -> None:
        subscores_json = json.dumps(evaluation.subscores, sort_keys=True)
        with self._lock, self._connection:
            self._ensure_conversation(conversation_id)
            self._connection.execute(
                """
                INSERT INTO run_evaluations(
                    run_id, conversation_id, available, score, confidence, band, rationale, subscores_json, error_code
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    conversation_id = excluded.conversation_id,
                    available = excluded.available,
                    score = excluded.score,
                    confidence = excluded.confidence,
                    band = excluded.band,
                    rationale = excluded.rationale,
                    subscores_json = excluded.subscores_json,
                    error_code = excluded.error_code,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    run_id,
                    conversation_id,
                    1 if evaluation.available else 0,
                    evaluation.score,
                    evaluation.confidence,
                    evaluation.band.value,
                    evaluation.rationale,
                    subscores_json,
                    evaluation.error_code,
                ),
            )

    def get_run_evaluation(self, run_id: str) -> CriticEvaluation | None:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT available, score, confidence, band, rationale, subscores_json, error_code
                FROM run_evaluations
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()
        if row is None:
            return None

        return CriticEvaluation(
            available=bool(row["available"]),
            score=row["score"],
            confidence=row["confidence"],
            band=CriticBand(str(row["band"])),
            rationale=str(row["rationale"]),
            subscores=json.loads(str(row["subscores_json"] or "{}")),
            error_code=row["error_code"],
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

    def create_conversation_document(
        self,
        conversation_id: str,
        filename: str,
        document_id: str | None = None,
    ) -> ConversationDocument:
        identifier = document_id or uuid4().hex
        with self._lock, self._connection:
            self._ensure_conversation(conversation_id)
            self._connection.execute(
                """
                INSERT INTO conversation_documents(document_id, conversation_id, filename)
                VALUES (?, ?, ?)
                """,
                (identifier, conversation_id, filename),
            )
            row = self._connection.execute(
                """
                SELECT document_id, conversation_id, filename, created_at, detached_at
                FROM conversation_documents
                WHERE conversation_id = ? AND document_id = ?
                """,
                (conversation_id, identifier),
            ).fetchone()
        if row is None:
            raise RuntimeError("Failed to create conversation document")
        return ConversationDocument.from_row(row)

    def list_conversation_documents(
        self,
        conversation_id: str,
        *,
        active_only: bool = True,
    ) -> list[ConversationDocument]:
        where_clause = "WHERE conversation_id = ?"
        params: list[object] = [conversation_id]
        if active_only:
            where_clause += " AND detached_at IS NULL"

        query = f"""
            SELECT document_id, conversation_id, filename, created_at, detached_at
            FROM conversation_documents
            {where_clause}
            ORDER BY rowid ASC
        """

        with self._lock:
            rows = self._connection.execute(query, params).fetchall()
        return [ConversationDocument.from_row(row) for row in rows]

    def detach_conversation_document(self, conversation_id: str, document_id: str) -> bool:
        with self._lock, self._connection:
            cursor = self._connection.execute(
                """
                UPDATE conversation_documents
                SET detached_at = COALESCE(detached_at, CURRENT_TIMESTAMP)
                WHERE conversation_id = ? AND document_id = ?
                """,
                (conversation_id, document_id),
            )
        return cursor.rowcount > 0

    def _ensure_conversation(self, conversation_id: str) -> None:
        self._connection.execute(
            "INSERT OR IGNORE INTO conversations(conversation_id) VALUES (?)",
            (conversation_id,),
        )
