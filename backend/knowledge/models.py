from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from sqlite3 import Row


@dataclass(frozen=True)
class ConversationDocument:
    document_id: str
    conversation_id: str
    filename: str
    created_at: datetime
    detached_at: datetime | None

    @classmethod
    def from_row(cls, row: Row) -> "ConversationDocument":
        return cls(
            document_id=str(row["document_id"]),
            conversation_id=str(row["conversation_id"]),
            filename=str(row["filename"]),
            created_at=datetime.fromisoformat(str(row["created_at"])),
            detached_at=(
                datetime.fromisoformat(str(row["detached_at"]))
                if row["detached_at"] is not None
                else None
            ),
        )
