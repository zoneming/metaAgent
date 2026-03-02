from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

from backend.knowledge.models import IngestionResult, KnowledgeChunk
from backend.knowledge.store import KnowledgeStore

PageExtractor = Callable[[bytes], list[tuple[int, str]]]

if TYPE_CHECKING:
    from backend.chat.repository import ChatRepository


class KnowledgeIngestService:
    def __init__(
        self,
        repository: ChatRepository,
        store: KnowledgeStore,
        *,
        page_extractor: PageExtractor | None = None,
        chunk_size: int = 900,
        chunk_overlap: int = 120,
    ) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be > 0")
        if chunk_overlap < 0:
            raise ValueError("chunk_overlap must be >= 0")
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be < chunk_size")

        self._repository = repository
        self._store = store
        self._page_extractor = page_extractor or extract_pdf_pages
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap

    def ingest_pdf(
        self,
        *,
        conversation_id: str,
        filename: str,
        pdf_bytes: bytes,
        document_id: str | None = None,
    ) -> IngestionResult:
        document = self._repository.create_conversation_document(
            conversation_id=conversation_id,
            filename=filename,
            document_id=document_id,
        )

        pages = self._page_extractor(pdf_bytes)
        chunks = list(
            self._chunk_pages(
                conversation_id=conversation_id,
                document_id=document.document_id,
                filename=filename,
                pages=pages,
            )
        )
        self._store.upsert_chunks(
            conversation_id=conversation_id,
            document_id=document.document_id,
            chunks=chunks,
        )
        return IngestionResult(document=document, chunk_count=len(chunks))

    def list_retrieval_chunks(self, conversation_id: str) -> list[KnowledgeChunk]:
        active_documents = self._repository.list_conversation_documents(
            conversation_id,
            active_only=True,
        )
        if not active_documents:
            return []

        active_document_ids = [document.document_id for document in active_documents]
        return self._store.list_chunks(
            conversation_id=conversation_id,
            document_ids=active_document_ids,
        )

    def _chunk_pages(
        self,
        *,
        conversation_id: str,
        document_id: str,
        filename: str,
        pages: list[tuple[int, str]],
    ) -> Iterable[KnowledgeChunk]:
        chunk_index = 0
        for page_number, raw_text in pages:
            normalized_text = " ".join(raw_text.split())
            if not normalized_text:
                continue

            start = 0
            while start < len(normalized_text):
                end = min(len(normalized_text), start + self._chunk_size)
                chunk_text = normalized_text[start:end].strip()
                if chunk_text:
                    yield KnowledgeChunk(
                        chunk_id=f"{document_id}:{chunk_index}",
                        conversation_id=conversation_id,
                        document_id=document_id,
                        filename=filename,
                        text=chunk_text,
                        chunk_index=chunk_index,
                        page_start=page_number,
                        page_end=page_number,
                    )
                    chunk_index += 1

                if end == len(normalized_text):
                    break
                start = max(end - self._chunk_overlap, start + 1)


def extract_pdf_pages(pdf_bytes: bytes) -> list[tuple[int, str]]:
    try:
        import fitz
    except ImportError:
        decoded = pdf_bytes.decode("utf-8", errors="ignore")
        return [(1, decoded)] if decoded.strip() else []

    pages: list[tuple[int, str]] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
        for index, page in enumerate(document, start=1):
            pages.append((index, page.get_text("text")))
    return pages
