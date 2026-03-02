from pathlib import Path

from backend.chat.repository import ChatRepository
from backend.knowledge.models import ConversationDocument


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
