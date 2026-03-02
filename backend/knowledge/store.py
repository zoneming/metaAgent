from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from backend.knowledge.models import KnowledgeChunk


class KnowledgeStore(Protocol):
    def upsert_chunks(
        self,
        conversation_id: str,
        document_id: str,
        chunks: Iterable[KnowledgeChunk],
    ) -> None: ...

    def list_chunks(self, conversation_id: str, document_ids: list[str] | None = None) -> list[KnowledgeChunk]: ...


class InMemoryKnowledgeStore:
    def __init__(self) -> None:
        self._chunks_by_conversation: dict[str, list[KnowledgeChunk]] = {}

    def upsert_chunks(
        self,
        conversation_id: str,
        document_id: str,
        chunks: Iterable[KnowledgeChunk],
    ) -> None:
        existing = self._chunks_by_conversation.setdefault(conversation_id, [])
        by_id = {chunk.chunk_id: chunk for chunk in existing}
        for chunk in chunks:
            if chunk.conversation_id != conversation_id or chunk.document_id != document_id:
                raise ValueError("Chunk scope mismatch")
            by_id[chunk.chunk_id] = chunk

        # Preserve deterministic ordering by chunk_index.
        self._chunks_by_conversation[conversation_id] = sorted(
            by_id.values(),
            key=lambda chunk: chunk.chunk_index,
        )

    def list_chunks(self, conversation_id: str, document_ids: list[str] | None = None) -> list[KnowledgeChunk]:
        chunks = list(self._chunks_by_conversation.get(conversation_id, []))
        if not document_ids:
            return chunks
        allowed = set(document_ids)
        return [chunk for chunk in chunks if chunk.document_id in allowed]


class ChromaKnowledgeStore:
    def __init__(self, persist_directory: str) -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("chromadb is required for ChromaKnowledgeStore") from exc

        self._client = chromadb.PersistentClient(path=persist_directory)

    def _collection_name(self, conversation_id: str) -> str:
        return f"conversation_{conversation_id}"

    def upsert_chunks(
        self,
        conversation_id: str,
        document_id: str,
        chunks: Iterable[KnowledgeChunk],
    ) -> None:
        chunk_list = list(chunks)
        if not chunk_list:
            return

        collection = self._client.get_or_create_collection(
            name=self._collection_name(conversation_id)
        )
        collection.upsert(
            ids=[chunk.chunk_id for chunk in chunk_list],
            documents=[chunk.text for chunk in chunk_list],
            metadatas=[chunk.metadata() for chunk in chunk_list],
        )

    def list_chunks(self, conversation_id: str, document_ids: list[str] | None = None) -> list[KnowledgeChunk]:
        collection = self._client.get_or_create_collection(
            name=self._collection_name(conversation_id)
        )
        data = collection.get(include=["documents", "metadatas"])

        chunks: list[KnowledgeChunk] = []
        for chunk_id, text, metadata in zip(
            data.get("ids", []),
            data.get("documents", []),
            data.get("metadatas", []),
            strict=False,
        ):
            if metadata is None:
                continue
            if document_ids and str(metadata.get("document_id")) not in document_ids:
                continue
            chunks.append(
                KnowledgeChunk(
                    chunk_id=str(chunk_id),
                    conversation_id=str(metadata.get("conversation_id", conversation_id)),
                    document_id=str(metadata.get("document_id", "")),
                    filename=str(metadata.get("filename", "")),
                    text=str(text),
                    chunk_index=int(metadata.get("chunk_index", 0)),
                    page_start=int(metadata.get("page_start", 1)),
                    page_end=int(metadata.get("page_end", 1)),
                )
            )

        return sorted(chunks, key=lambda chunk: chunk.chunk_index)
