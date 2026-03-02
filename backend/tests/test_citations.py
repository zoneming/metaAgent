from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.chat.repository import ChatRepository
from backend.chat.service import ChatService
from backend.events.schema import TokenEvent
from backend.knowledge.citations import format_answer_with_citations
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


def test_formatter_adds_inline_citation_markers_and_sources_block() -> None:
    answer = "Websocket acknowledgements are emitted immediately. They include run identifiers."
    evidence = [
        EvidenceRecord(
            source_type="doc",
            source_label="active.pdf",
            source_url=None,
            confidence=0.9,
            chunk_id="doc-1:0",
            document_id="doc-1",
            text="Ack events include run identifiers.",
            page_start=1,
            page_end=1,
        )
    ]

    formatted = format_answer_with_citations(answer, evidence)

    assert "[1]" in formatted
    assert "Sources:" in formatted
    assert "[1] (doc) active.pdf" in formatted


def test_formatter_labels_weak_and_unreachable_evidence() -> None:
    answer = "This answer combines document and web evidence."
    evidence = [
        EvidenceRecord(
            source_type="doc",
            source_label="active.pdf",
            source_url=None,
            confidence=0.2,
            chunk_id="doc-1:0",
            document_id="doc-1",
            text="Low confidence snippet.",
            page_start=2,
            page_end=2,
        ),
        EvidenceRecord(
            source_type="web",
            source_label="Example",
            source_url="https://example.com",
            confidence=0.8,
            chunk_id="web-1",
            document_id="web-1",
            text="Web source.",
            page_start=1,
            page_end=1,
            reachable=False,
        ),
    ]

    formatted = format_answer_with_citations(answer, evidence)

    assert "weak evidence" in formatted
    assert "unreachable source" in formatted
    assert "[Example](https://example.com)" in formatted


class _FakeRuntime:
    def execute_stream(self, **_: Any) -> tuple[list[Any], str]:
        return ([], "Grounded response from runtime.")


async def _capture(event: object, captured: list[object]) -> None:
    captured.append(event)


def test_chat_service_formats_response_with_citations(tmp_path: Path) -> None:
    repository = ChatRepository(str(tmp_path / "chat.db"))
    conversation_id = repository.create_conversation("conv-cite")
    repository.append_message(
        conversation_id=conversation_id,
        role="user",
        content="How does this work?",
        run_id="run-1",
    )

    service = ChatService(
        repository=repository,
        pipeline_runtime=_FakeRuntime(),
        citation_formatter=format_answer_with_citations,
        evidence_resolver=lambda **_: [
            EvidenceRecord(
                source_type="doc",
                source_label="active.pdf",
                source_url=None,
                confidence=0.9,
                chunk_id="doc-1:0",
                document_id="doc-1",
                text="Grounding evidence.",
                page_start=1,
                page_end=1,
            )
        ],
    )

    captured: list[object] = []

    import asyncio

    assistant_text = asyncio.run(
        service.run_message(
            run_id="run-1",
            conversation_id=conversation_id,
            content="How does this work?",
            emit=lambda event: _capture(event, captured),
        )
    )

    assert "[1]" in assistant_text
    assert "Sources:" in assistant_text
    assert any(isinstance(event, TokenEvent) and "[1]" in event.token for event in captured)
