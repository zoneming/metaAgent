from __future__ import annotations

from pathlib import Path

from backend.chat.repository import ChatRepository
from backend.knowledge.ingest import KnowledgeIngestService
from backend.knowledge.store import InMemoryKnowledgeStore
from backend.knowledge.retrieve import EvidenceRecord, retrieve_document_evidence


def test_retrieve_returns_normalized_document_evidence(tmp_path: Path) -> None:
    repository = ChatRepository(str(tmp_path / "chat.db"))
    store = InMemoryKnowledgeStore()
    ingest_service = KnowledgeIngestService(
        repository=repository,
        store=store,
        page_extractor=lambda pdf_bytes: [(1, pdf_bytes.decode("utf-8"))],
        chunk_size=80,
        chunk_overlap=10,
    )

    inactive = ingest_service.ingest_pdf(
        conversation_id="conv-citations",
        filename="inactive.pdf",
        pdf_bytes=b"Legacy context that should not be retrieved.",
    ).document
    ingest_service.ingest_pdf(
        conversation_id="conv-citations",
        filename="active.pdf",
        pdf_bytes=b"Current architecture uses websocket acknowledgements and citation tracking.",
    )
    repository.detach_conversation_document(
        conversation_id="conv-citations",
        document_id=inactive.document_id,
    )

    evidence = retrieve_document_evidence(
        conversation_id="conv-citations",
        query_text="How do websocket acknowledgements work?",
        ingest_service=ingest_service,
        max_results=5,
    )

    assert evidence
    assert all(isinstance(entry, EvidenceRecord) for entry in evidence)
    assert {entry.source_type for entry in evidence} == {"doc"}
    assert all(entry.source_label == "active.pdf" for entry in evidence)
    assert all(entry.source_url is None for entry in evidence)
    assert all(0.0 <= entry.confidence <= 1.0 for entry in evidence)
    assert all(entry.document_id != inactive.document_id for entry in evidence)
    assert all(entry.chunk_id for entry in evidence)
