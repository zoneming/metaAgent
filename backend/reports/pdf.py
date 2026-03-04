from __future__ import annotations

from dataclasses import dataclass

from backend.chat.repository import ChatRepository


class ConversationNotFoundError(Exception):
    pass


class EmptyConversationError(Exception):
    pass


@dataclass(frozen=True)
class ReportMessage:
    role: str
    content: str
    run_id: str | None
    created_at: str


@dataclass(frozen=True)
class PlanStepSummary:
    step_id: str
    agent_role: str
    goal: str


@dataclass(frozen=True)
class EvaluationSummary:
    score: float | None
    confidence: float | None
    band: str
    rationale: str


@dataclass(frozen=True)
class ConversationReportSnapshot:
    conversation_id: str
    messages: list[ReportMessage]
    citations: list[str]
    plan_steps: list[PlanStepSummary]
    evaluation: EvaluationSummary | None


def build_conversation_report_snapshot(
    *,
    repository: ChatRepository,
    conversation_id: str,
    max_messages: int = 200,
) -> ConversationReportSnapshot:
    if not repository.conversation_exists(conversation_id):
        raise ConversationNotFoundError("Conversation not found.")

    raw_messages = repository.list_messages_window(conversation_id=conversation_id, max_messages=max_messages)
    if not raw_messages:
        raise EmptyConversationError("Conversation has no messages to export.")

    messages = [
        ReportMessage(
            role=str(message.get("role", "")),
            content=str(message.get("content", "")),
            run_id=str(message["run_id"]) if message.get("run_id") else None,
            created_at=str(message.get("created_at", "")),
        )
        for message in raw_messages
    ]
    events = repository.list_events(conversation_id)
    return ConversationReportSnapshot(
        conversation_id=conversation_id,
        messages=messages,
        citations=_extract_citations(messages),
        plan_steps=_extract_latest_plan_steps(events),
        evaluation=_extract_latest_evaluation(events),
    )


def render_conversation_pdf(snapshot: ConversationReportSnapshot) -> bytes:
    lines: list[str] = []
    lines.append("Conversation Report")
    lines.append(f"Conversation ID: {snapshot.conversation_id}")
    lines.append("")
    lines.append("Transcript")
    for message in snapshot.messages:
        role = message.role.upper() if message.role else "UNKNOWN"
        run = f" run={message.run_id}" if message.run_id else ""
        content = " ".join(message.content.split())
        lines.append(f"- {role}{run}: {content}")
    lines.append("")
    lines.append("Citations")
    if snapshot.citations:
        for citation in snapshot.citations:
            lines.append(f"- {citation}")
    else:
        lines.append("- None")
    lines.append("")
    lines.append("Plan Summary")
    if snapshot.plan_steps:
        for step in snapshot.plan_steps:
            lines.append(f"- [{step.step_id}] {step.agent_role}: {step.goal}")
    else:
        lines.append("- None")
    lines.append("")
    lines.append("Evaluation Summary")
    if snapshot.evaluation is None:
        lines.append("- unavailable")
    else:
        score = "None" if snapshot.evaluation.score is None else f"{snapshot.evaluation.score:.2f}"
        confidence = "None" if snapshot.evaluation.confidence is None else f"{snapshot.evaluation.confidence:.2f}"
        lines.append(f"- score: {score}")
        lines.append(f"- confidence: {confidence}")
        lines.append(f"- band: {snapshot.evaluation.band}")
        lines.append(f"- rationale: {snapshot.evaluation.rationale}")

    return _build_single_page_pdf(lines)


def _extract_citations(messages: list[ReportMessage]) -> list[str]:
    citations: list[str] = []
    for message in messages:
        if message.role != "assistant":
            continue
        for line in message.content.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and "]" in stripped:
                citations.append(stripped)
    return citations


def _extract_latest_plan_steps(events: list[dict[str, object]]) -> list[PlanStepSummary]:
    for event in reversed(events):
        if event.get("event_type") != "plan_ready":
            continue
        payload = event.get("payload", {})
        if not isinstance(payload, dict):
            continue
        raw_steps = payload.get("steps", [])
        if not isinstance(raw_steps, list):
            return []
        steps: list[PlanStepSummary] = []
        for index, step in enumerate(raw_steps, start=1):
            if not isinstance(step, dict):
                continue
            step_id = str(step.get("step_id") or f"step-{index}")
            agent_role = str(step.get("agent_role") or "unknown")
            goal = str(step.get("goal") or "")
            steps.append(PlanStepSummary(step_id=step_id, agent_role=agent_role, goal=goal))
        return steps
    return []


def _extract_latest_evaluation(events: list[dict[str, object]]) -> EvaluationSummary | None:
    for event in reversed(events):
        if event.get("event_type") != "evaluation_completed":
            continue
        payload = event.get("payload", {})
        if not isinstance(payload, dict):
            continue
        return EvaluationSummary(
            score=float(payload["score"]) if payload.get("score") is not None else None,
            confidence=float(payload["confidence"]) if payload.get("confidence") is not None else None,
            band=str(payload.get("band") or "unavailable"),
            rationale=str(payload.get("rationale") or ""),
        )
    return None


def _build_single_page_pdf(lines: list[str]) -> bytes:
    max_lines = 60
    clipped = [_normalize_line(line) for line in lines[:max_lines]]
    content_stream = "BT\n/F1 11 Tf\n72 770 Td\n"
    for index, line in enumerate(clipped):
        if index > 0:
            content_stream += "T*\n"
        content_stream += f"({_escape_pdf_text(line)}) Tj\n"
    content_stream += "ET\n"
    content_bytes = content_stream.encode("latin-1", errors="replace")

    objects: list[str | bytes] = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content_bytes), content_bytes),
    ]

    pdf = bytearray()
    pdf.extend(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        if isinstance(obj, bytes):
            pdf.extend(obj)
        else:
            pdf.extend(obj.encode("ascii"))
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            "trailer\n"
            f"<< /Size {len(offsets)} /Root 1 0 R >>\n"
            "startxref\n"
            f"{xref_offset}\n"
            "%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)


def _escape_pdf_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _normalize_line(value: str) -> str:
    flattened = " ".join(value.split())
    if len(flattened) <= 110:
        return flattened
    return f"{flattened[:107]}..."
