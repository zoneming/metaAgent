from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from backend.knowledge.ingest import KnowledgeIngestService


@dataclass(frozen=True)
class EvidenceRecord:
    source_type: str
    source_label: str
    source_url: str | None
    confidence: float
    chunk_id: str
    document_id: str
    text: str
    page_start: int
    page_end: int
    reachable: bool = True


def retrieve_document_evidence(
    *,
    conversation_id: str,
    query_text: str,
    ingest_service: KnowledgeIngestService,
    max_results: int = 6,
    external_evidence: Iterable[EvidenceRecord] | None = None,
) -> list[EvidenceRecord]:
    if max_results <= 0:
        return []

    query_tokens = _tokenize(query_text)
    chunk_candidates: list[tuple[float, int, EvidenceRecord]] = []
    for chunk in ingest_service.list_retrieval_chunks(conversation_id):
        score = _score_chunk(query_tokens, chunk.text)
        chunk_candidates.append(
            (
                score,
                chunk.chunk_index,
                EvidenceRecord(
                    source_type="doc",
                    source_label=chunk.filename,
                    source_url=None,
                    confidence=round(score, 3),
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    text=chunk.text,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                ),
            )
        )

    # Document evidence is always ranked ahead of non-document placeholders.
    ranked_documents = [entry for _, _, entry in sorted(chunk_candidates, key=lambda row: (-row[0], row[1]))]
    document_slice = ranked_documents[:max_results]

    if not external_evidence or len(document_slice) >= max_results:
        return document_slice

    remaining = max_results - len(document_slice)
    return [*document_slice, *list(external_evidence)[:remaining]]


def _tokenize(text: str) -> set[str]:
    return {token.lower() for token in re.findall(r"[A-Za-z0-9_]+", text)}


def _score_chunk(query_tokens: set[str], chunk_text: str) -> float:
    if not query_tokens:
        return 0.5
    chunk_tokens = _tokenize(chunk_text)
    if not chunk_tokens:
        return 0.0
    overlap = len(query_tokens & chunk_tokens)
    if overlap == 0:
        return 0.1
    return min(1.0, overlap / len(query_tokens))
