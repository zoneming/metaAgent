from __future__ import annotations

import re

from backend.knowledge.retrieve import EvidenceRecord


def format_answer_with_citations(answer_text: str, evidence: list[EvidenceRecord]) -> str:
    stripped_answer = answer_text.strip()
    if not stripped_answer:
        return ""
    if not evidence:
        return stripped_answer

    numbered = _assign_citation_numbers(evidence)
    cited_answer = _inject_inline_markers(stripped_answer, numbered)
    sources_block = _render_sources_block(numbered)
    return f"{cited_answer}\n\nSources:\n{sources_block}"


def _assign_citation_numbers(evidence: list[EvidenceRecord]) -> list[tuple[int, EvidenceRecord]]:
    seen: dict[tuple[str, str, str | None, str], int] = {}
    numbered: list[tuple[int, EvidenceRecord]] = []
    next_number = 1
    for entry in evidence:
        key = (entry.source_type, entry.source_label, entry.source_url, entry.chunk_id)
        number = seen.get(key)
        if number is None:
            number = next_number
            seen[key] = number
            next_number += 1
        numbered.append((number, entry))
    return numbered


def _inject_inline_markers(answer_text: str, numbered: list[tuple[int, EvidenceRecord]]) -> str:
    chunks = re.split(r"(?<=[.!?])\s+", answer_text)
    cited_chunks: list[str] = []
    for index, chunk in enumerate(chunks):
        clean_chunk = chunk.strip()
        if not clean_chunk:
            continue
        citation_number = numbered[min(index, len(numbered) - 1)][0]
        if re.search(r"\[\d+\]\s*$", clean_chunk):
            cited_chunks.append(clean_chunk)
            continue
        cited_chunks.append(f"{clean_chunk} [{citation_number}]")
    return " ".join(cited_chunks)


def _render_sources_block(numbered: list[tuple[int, EvidenceRecord]]) -> str:
    unique_sources: dict[int, EvidenceRecord] = {}
    for number, entry in numbered:
        unique_sources.setdefault(number, entry)

    lines: list[str] = []
    for number in sorted(unique_sources):
        entry = unique_sources[number]
        source_label = entry.source_label
        if entry.source_url:
            source_label = f"[{entry.source_label}]({entry.source_url})"
        line = f"[{number}] ({entry.source_type}) {source_label}"
        if entry.source_type == "doc":
            line += f" pages {entry.page_start}-{entry.page_end}"
        if not entry.reachable:
            line += " - unreachable source"
        elif entry.confidence < 0.3:
            line += " - weak evidence"
        lines.append(line)
    return "\n".join(lines)
