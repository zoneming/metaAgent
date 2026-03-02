from pathlib import Path

from backend.chat.repository import ChatRepository
from backend.knowledge.models import ConversationDocument
from backend.knowledge.ingest import KnowledgeIngestService
from backend.knowledge.store import InMemoryKnowledgeStore


def test_document_metadata_is_conversation_scoped(tmp_path: Path) -> None:
    repo = ChatRepository(str(tmp_path / "chat.db"))

    first_doc = repo.create_conversation_document(
        conversation_id="conv-a",
        filename="alpha.pdf",
    )
    second_doc = repo.create_conversation_document(
        conversation_id="conv-a",
        filename="beta.pdf",
    )
    other_doc = repo.create_conversation_document(
        conversation_id="conv-b",
        filename="gamma.pdf",
    )

    assert isinstance(first_doc, ConversationDocument)
    assert first_doc.document_id != second_doc.document_id
    assert first_doc.conversation_id == "conv-a"

    all_conv_a_docs = repo.list_conversation_documents("conv-a", active_only=False)
    assert [doc.document_id for doc in all_conv_a_docs] == [
        first_doc.document_id,
        second_doc.document_id,
    ]

    repo.detach_conversation_document(
        conversation_id="conv-a",
        document_id=first_doc.document_id,
    )

    active_conv_a_docs = repo.list_conversation_documents("conv-a", active_only=True)
    assert [doc.document_id for doc in active_conv_a_docs] == [second_doc.document_id]
    assert all(doc.detached_at is None for doc in active_conv_a_docs)

    all_conv_a_docs_after_detach = repo.list_conversation_documents("conv-a", active_only=False)
    assert [doc.document_id for doc in all_conv_a_docs_after_detach] == [
        first_doc.document_id,
        second_doc.document_id,
    ]
    assert all_conv_a_docs_after_detach[0].detached_at is not None

    conv_b_docs = repo.list_conversation_documents("conv-b", active_only=False)
    assert [doc.document_id for doc in conv_b_docs] == [other_doc.document_id]


def test_ingest_stores_chunks_with_source_metadata(tmp_path: Path) -> None:
    repo = ChatRepository(str(tmp_path / "chat.db"))
    store = InMemoryKnowledgeStore()
    service = KnowledgeIngestService(
        repository=repo,
        store=store,
        page_extractor=lambda _pdf: [
            (1, "Alpha section one. Alpha section two."),
            (2, "Beta section one. Beta section two."),
        ],
        chunk_size=32,
        chunk_overlap=8,
    )

    result = service.ingest_pdf(
        conversation_id="conv-ingest",
        filename="evidence.pdf",
        pdf_bytes=b"%PDF-1.7",
    )

    assert result.document.conversation_id == "conv-ingest"
    assert result.document.filename == "evidence.pdf"
    assert result.chunk_count >= 2

    stored_chunks = store.list_chunks(
        conversation_id="conv-ingest",
        document_ids=[result.document.document_id],
    )
    assert len(stored_chunks) == result.chunk_count
    for expected_index, chunk in enumerate(stored_chunks):
        assert chunk.conversation_id == "conv-ingest"
        assert chunk.document_id == result.document.document_id
        assert chunk.filename == "evidence.pdf"
        assert chunk.chunk_index == expected_index
        assert chunk.page_start >= 1
        assert chunk.page_end >= chunk.page_start
        assert chunk.text.strip()


def test_multi_document_ingestion_is_conversation_isolated(tmp_path: Path) -> None:
    repo = ChatRepository(str(tmp_path / "chat.db"))
    store = InMemoryKnowledgeStore()
    service = KnowledgeIngestService(
        repository=repo,
        store=store,
        page_extractor=lambda pdf_bytes: [(1, pdf_bytes.decode("utf-8"))],
        chunk_size=24,
        chunk_overlap=4,
    )

    doc_a = service.ingest_pdf(
        conversation_id="conv-shared",
        filename="alpha.pdf",
        pdf_bytes=b"alpha facts alpha facts",
    ).document
    doc_b = service.ingest_pdf(
        conversation_id="conv-shared",
        filename="beta.pdf",
        pdf_bytes=b"beta facts beta facts",
    ).document
    doc_other = service.ingest_pdf(
        conversation_id="conv-other",
        filename="gamma.pdf",
        pdf_bytes=b"gamma facts gamma facts",
    ).document

    shared_chunks = store.list_chunks("conv-shared")
    assert shared_chunks
    assert {chunk.document_id for chunk in shared_chunks} == {doc_a.document_id, doc_b.document_id}

    other_chunks = store.list_chunks("conv-other")
    assert other_chunks
    assert {chunk.document_id for chunk in other_chunks} == {doc_other.document_id}


def test_detached_documents_are_excluded_from_retrieval_helper(tmp_path: Path) -> None:
    repo = ChatRepository(str(tmp_path / "chat.db"))
    store = InMemoryKnowledgeStore()
    service = KnowledgeIngestService(
        repository=repo,
        store=store,
        page_extractor=lambda pdf_bytes: [(1, pdf_bytes.decode("utf-8"))],
        chunk_size=18,
        chunk_overlap=3,
    )

    old_doc = service.ingest_pdf(
        conversation_id="conv-detach",
        filename="old.pdf",
        pdf_bytes=b"old evidence old evidence",
    ).document
    new_doc = service.ingest_pdf(
        conversation_id="conv-detach",
        filename="new.pdf",
        pdf_bytes=b"new evidence new evidence",
    ).document

    repo.detach_conversation_document(
        conversation_id="conv-detach",
        document_id=old_doc.document_id,
    )

    retrieval_chunks = service.list_retrieval_chunks("conv-detach")
    assert retrieval_chunks
    assert {chunk.document_id for chunk in retrieval_chunks} == {new_doc.document_id}

    all_chunks = store.list_chunks("conv-detach")
    assert old_doc.document_id in {chunk.document_id for chunk in all_chunks}
