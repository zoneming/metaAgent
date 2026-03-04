from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from threading import RLock
from urllib.parse import urlparse
from uuid import uuid4

from backend.db.connection import create_sqlite_connection
from backend.evaluation.contracts import CriticBand, CriticEvaluation
from backend.knowledge.models import ConversationDocument
from backend.strategy.contracts import RunQualityPoint, StrategySnapshot, StrategyUpdateRecord


@dataclass(frozen=True)
class FeedbackRecord:
    id: int
    conversation_id: str
    run_id: str | None
    feedback_type: str
    note: str | None
    source_url: str | None
    source_domain: str | None
    created_at: str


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

    def list_recent_quality_window(self, conversation_id: str, limit: int) -> list[RunQualityPoint]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT run_id, score, available, created_at, rowid
                FROM (
                    SELECT run_id, score, available, created_at, rowid
                    FROM run_evaluations
                    WHERE conversation_id = ? AND available = 1 AND score IS NOT NULL
                    ORDER BY rowid DESC
                    LIMIT ?
                ) recent
                ORDER BY rowid ASC
                """,
                (conversation_id, limit),
            ).fetchall()

        return [
            RunQualityPoint(
                run_id=str(row["run_id"]),
                score=float(row["score"]),
                available=bool(row["available"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def count_recent_quality_points(self, conversation_id: str) -> int:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT COUNT(*) AS count
                FROM run_evaluations
                WHERE conversation_id = ? AND available = 1 AND score IS NOT NULL
                """,
                (conversation_id,),
            ).fetchone()
        return int(row["count"]) if row is not None else 0

    def count_recent_quality_points_after_rowid(self, conversation_id: str, rowid: int) -> int:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT COUNT(*) AS count
                FROM run_evaluations
                WHERE conversation_id = ? AND available = 1 AND score IS NOT NULL AND rowid > ?
                """,
                (conversation_id, rowid),
            ).fetchone()
        return int(row["count"]) if row is not None else 0

    def get_latest_quality_rowid(self, conversation_id: str) -> int | None:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT rowid
                FROM run_evaluations
                WHERE conversation_id = ? AND available = 1 AND score IS NOT NULL
                ORDER BY rowid DESC
                LIMIT 1
                """,
                (conversation_id,),
            ).fetchone()
        if row is None:
            return None
        return int(row["rowid"])

    def create_strategy_version(self, snapshot: StrategySnapshot) -> StrategySnapshot:
        with self._lock, self._connection:
            self._ensure_conversation(snapshot.conversation_id)
            self._connection.execute(
                """
                INSERT INTO strategy_versions(
                    conversation_id,
                    version,
                    retrieval_depth,
                    executor_model,
                    critic_model,
                    verification_level,
                    rationale,
                    effective_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot.conversation_id,
                    snapshot.version,
                    snapshot.retrieval_depth,
                    snapshot.executor_model,
                    snapshot.critic_model,
                    snapshot.verification_level,
                    snapshot.rationale,
                    snapshot.effective_at,
                ),
            )
            row = self._connection.execute(
                """
                SELECT
                    conversation_id,
                    version,
                    retrieval_depth,
                    executor_model,
                    critic_model,
                    verification_level,
                    rationale,
                    effective_at,
                    created_at
                FROM strategy_versions
                WHERE conversation_id = ? AND version = ?
                """,
                (snapshot.conversation_id, snapshot.version),
            ).fetchone()

        if row is None:
            raise RuntimeError("Failed to persist strategy version")

        return StrategySnapshot(
            conversation_id=str(row["conversation_id"]),
            version=int(row["version"]),
            retrieval_depth=int(row["retrieval_depth"]),
            executor_model=str(row["executor_model"]),
            critic_model=row["critic_model"],
            verification_level=str(row["verification_level"]),
            rationale=str(row["rationale"]),
            effective_at=str(row["effective_at"]),
            created_at=str(row["created_at"]),
        )

    def get_latest_strategy(self, conversation_id: str) -> StrategySnapshot | None:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT
                    conversation_id,
                    version,
                    retrieval_depth,
                    executor_model,
                    critic_model,
                    verification_level,
                    rationale,
                    effective_at,
                    created_at
                FROM strategy_versions
                WHERE conversation_id = ?
                ORDER BY version DESC
                LIMIT 1
                """,
                (conversation_id,),
            ).fetchone()

        if row is None:
            return None

        return StrategySnapshot(
            conversation_id=str(row["conversation_id"]),
            version=int(row["version"]),
            retrieval_depth=int(row["retrieval_depth"]),
            executor_model=str(row["executor_model"]),
            critic_model=row["critic_model"],
            verification_level=str(row["verification_level"]),
            rationale=str(row["rationale"]),
            effective_at=str(row["effective_at"]),
            created_at=str(row["created_at"]),
        )

    def list_strategy_versions(self, conversation_id: str, limit: int = 20) -> list[StrategySnapshot]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT
                    conversation_id,
                    version,
                    retrieval_depth,
                    executor_model,
                    critic_model,
                    verification_level,
                    rationale,
                    effective_at,
                    created_at
                FROM strategy_versions
                WHERE conversation_id = ?
                ORDER BY version ASC
                LIMIT ?
                """,
                (conversation_id, limit),
            ).fetchall()

        return [
            StrategySnapshot(
                conversation_id=str(row["conversation_id"]),
                version=int(row["version"]),
                retrieval_depth=int(row["retrieval_depth"]),
                executor_model=str(row["executor_model"]),
                critic_model=row["critic_model"],
                verification_level=str(row["verification_level"]),
                rationale=str(row["rationale"]),
                effective_at=str(row["effective_at"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def append_strategy_update(self, update: StrategyUpdateRecord) -> StrategyUpdateRecord:
        with self._lock, self._connection:
            self._ensure_conversation(update.conversation_id)
            self._connection.execute(
                """
                INSERT INTO strategy_updates(
                    conversation_id,
                    from_version,
                    to_version,
                    trigger_window_size,
                    trigger_ewma,
                    latest_quality_rowid,
                    changed_fields_json,
                    rationale,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP))
                """,
                (
                    update.conversation_id,
                    update.from_version,
                    update.to_version,
                    update.trigger_window_size,
                    update.trigger_ewma,
                    update.latest_quality_rowid,
                    json.dumps([entry.model_dump(mode="json") for entry in update.changed_fields], sort_keys=True),
                    update.rationale,
                    update.created_at,
                ),
            )
            row = self._connection.execute(
                """
                SELECT
                    conversation_id,
                    from_version,
                    to_version,
                    trigger_window_size,
                    trigger_ewma,
                    latest_quality_rowid,
                    changed_fields_json,
                    rationale,
                    created_at
                FROM strategy_updates
                WHERE conversation_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (update.conversation_id,),
            ).fetchone()

        if row is None:
            raise RuntimeError("Failed to persist strategy update")

        return StrategyUpdateRecord(
            conversation_id=str(row["conversation_id"]),
            from_version=int(row["from_version"]),
            to_version=int(row["to_version"]),
            trigger_window_size=int(row["trigger_window_size"]),
            trigger_ewma=float(row["trigger_ewma"]),
            changed_fields=json.loads(str(row["changed_fields_json"])),
            rationale=str(row["rationale"]),
            created_at=str(row["created_at"]),
            latest_quality_rowid=row["latest_quality_rowid"],
        )

    def list_strategy_updates(self, conversation_id: str, limit: int = 20) -> list[StrategyUpdateRecord]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT
                    conversation_id,
                    from_version,
                    to_version,
                    trigger_window_size,
                    trigger_ewma,
                    latest_quality_rowid,
                    changed_fields_json,
                    rationale,
                    created_at
                FROM strategy_updates
                WHERE conversation_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (conversation_id, limit),
            ).fetchall()

        return [
            StrategyUpdateRecord(
                conversation_id=str(row["conversation_id"]),
                from_version=int(row["from_version"]),
                to_version=int(row["to_version"]),
                trigger_window_size=int(row["trigger_window_size"]),
                trigger_ewma=float(row["trigger_ewma"]),
                changed_fields=json.loads(str(row["changed_fields_json"])),
                rationale=str(row["rationale"]),
                created_at=str(row["created_at"]),
                latest_quality_rowid=row["latest_quality_rowid"],
            )
            for row in rows
        ]

    def get_latest_strategy_update(self, conversation_id: str) -> StrategyUpdateRecord | None:
        updates = self.list_strategy_updates(conversation_id=conversation_id, limit=1)
        return updates[0] if updates else None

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

    def conversation_exists(self, conversation_id: str) -> bool:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT 1 AS found
                FROM conversations
                WHERE conversation_id = ?
                LIMIT 1
                """,
                (conversation_id,),
            ).fetchone()
        return row is not None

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

    def append_feedback(
        self,
        *,
        conversation_id: str,
        run_id: str | None,
        feedback_type: str,
        note: str | None = None,
        source_url: str | None = None,
    ) -> FeedbackRecord:
        source_domain = None
        if source_url:
            source_domain = urlparse(source_url).netloc or None

        with self._lock, self._connection:
            self._ensure_conversation(conversation_id)
            self._connection.execute(
                """
                INSERT INTO feedback_records(
                    conversation_id,
                    run_id,
                    feedback_type,
                    note,
                    source_url,
                    source_domain
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (conversation_id, run_id, feedback_type, note, source_url, source_domain),
            )
            row = self._connection.execute(
                """
                SELECT
                    id,
                    conversation_id,
                    run_id,
                    feedback_type,
                    note,
                    source_url,
                    source_domain,
                    created_at
                FROM feedback_records
                WHERE conversation_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (conversation_id,),
            ).fetchone()

        if row is None:
            raise RuntimeError("Failed to persist feedback record")

        return FeedbackRecord(
            id=int(row["id"]),
            conversation_id=str(row["conversation_id"]),
            run_id=row["run_id"],
            feedback_type=str(row["feedback_type"]),
            note=row["note"],
            source_url=row["source_url"],
            source_domain=row["source_domain"],
            created_at=str(row["created_at"]),
        )

    def list_feedback_window(self, *, conversation_id: str, limit: int = 20) -> list[FeedbackRecord]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT
                    id,
                    conversation_id,
                    run_id,
                    feedback_type,
                    note,
                    source_url,
                    source_domain,
                    created_at
                FROM (
                    SELECT
                        id,
                        conversation_id,
                        run_id,
                        feedback_type,
                        note,
                        source_url,
                        source_domain,
                        created_at
                    FROM feedback_records
                    WHERE conversation_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                ) recent
                ORDER BY id ASC
                """,
                (conversation_id, limit),
            ).fetchall()

        return [
            FeedbackRecord(
                id=int(row["id"]),
                conversation_id=str(row["conversation_id"]),
                run_id=row["run_id"],
                feedback_type=str(row["feedback_type"]),
                note=row["note"],
                source_url=row["source_url"],
                source_domain=row["source_domain"],
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def _ensure_conversation(self, conversation_id: str) -> None:
        self._connection.execute(
            "INSERT OR IGNORE INTO conversations(conversation_id) VALUES (?)",
            (conversation_id,),
        )
