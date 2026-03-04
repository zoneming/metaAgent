from __future__ import annotations

import asyncio
from typing import Any

from backend.chat.repository import ChatRepository
from backend.chat.service import ChatService
from backend.events.schema import TokenEvent
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.reports.contracts import ComparativeTable, ComparativeTableColumn, ComparativeTableRow
from backend.reports.tables import render_markdown_table


def test_render_markdown_table_is_deterministic_and_stable() -> None:
    table = ComparativeTable(
        columns=[
            ComparativeTableColumn(key="option", label="Option"),
            ComparativeTableColumn(key="pros", label="Pros"),
            ComparativeTableColumn(key="cons", label="Cons"),
        ],
        rows=[
            ComparativeTableRow(label="row-1", cells={"option": "Tool A", "pros": "Fast", "cons": "Costly"}),
            ComparativeTableRow(label="row-2", cells={"option": "Tool B", "pros": "Flexible", "cons": "Steeper setup"}),
        ],
    )

    expected = "\n".join(
        [
            "| Option | Pros | Cons |",
            "| --- | --- | --- |",
            "| Tool A | Fast | Costly |",
            "| Tool B | Flexible | Steeper setup |",
        ]
    )
    assert render_markdown_table(table) == expected


def test_render_markdown_table_handles_sparse_optional_cells() -> None:
    table = ComparativeTable(
        columns=[
            ComparativeTableColumn(key="option", label="Option"),
            ComparativeTableColumn(key="pros", label="Pros"),
            ComparativeTableColumn(key="cons", label="Cons"),
        ],
        rows=[
            ComparativeTableRow(label="row-1", cells={"option": "Tool A", "pros": "Fast", "cons": None}),
            ComparativeTableRow(label="row-2", cells={"option": "Tool B", "pros": None}),
        ],
    )

    rendered = render_markdown_table(table)
    expected = "\n".join(
        [
            "| Option | Pros | Cons |",
            "| --- | --- | --- |",
            "| Tool A | Fast | — |",
            "| Tool B | — | — |",
        ]
    )
    assert rendered == expected
    assert all(line.count("|") == 4 for line in rendered.splitlines())


def test_render_markdown_table_escapes_markdown_sensitive_characters() -> None:
    table = ComparativeTable(
        columns=[
            ComparativeTableColumn(key="option", label="Option"),
            ComparativeTableColumn(key="notes", label="Notes"),
        ],
        rows=[
            ComparativeTableRow(
                label="row-1",
                cells={"option": "Tool | A", "notes": "Line one\nLine two with \\ slash"},
            )
        ],
    )

    rendered = render_markdown_table(table)
    assert "| Tool \\| A | Line one<br>Line two with \\\\ slash |" in rendered


def test_render_markdown_table_ignores_unknown_cells_and_blank_values() -> None:
    table = ComparativeTable(
        columns=[
            ComparativeTableColumn(key="option", label="Option"),
            ComparativeTableColumn(key="notes", label="Notes"),
        ],
        rows=[
            ComparativeTableRow(
                label="row-1",
                cells={
                    "option": "Tool A",
                    "notes": "   ",
                    "unknown": "should not render",
                },
            )
        ],
    )

    rendered = render_markdown_table(table)
    assert "| Option | Notes |" in rendered
    assert "| Tool A | — |" in rendered
    assert "should not render" not in rendered


class _FakeRuntime:
    def __init__(self, response: str) -> None:
        self._response = response
        self.model_policy = PipelineStageModelPolicy(
            classifier_model="classify-model",
            planner_model="planner-model",
            executor_model="executor-model",
        )

    def execute_stream(self, **_: Any) -> tuple[list[Any], str]:
        return ([], self._response)


async def _capture(event: object, captured: list[object]) -> None:
    captured.append(event)


def test_chat_service_appends_comparative_table_and_preserves_citations(tmp_path) -> None:
    repository = ChatRepository(str(tmp_path / "chat.db"))
    conversation_id = repository.create_conversation("conv-compare")
    repository.append_message(
        conversation_id=conversation_id,
        role="user",
        content="Compare Tool A vs Tool B",
        run_id="run-1",
    )
    service = ChatService(
        repository=repository,
        pipeline_runtime=_FakeRuntime(
            "- Cost: Tool A: Higher upfront spend.\n- Flexibility: Tool B: Easier to customize."
        ),
        evidence_resolver=lambda **_: [],
        citation_formatter=lambda answer_text, _: f"{answer_text}\n\nSources:\n[1] example",
    )
    captured: list[object] = []

    assistant_text = asyncio.run(
        service.run_message(
            run_id="run-1",
            conversation_id=conversation_id,
            content="Compare Tool A vs Tool B",
            emit=lambda event: _capture(event, captured),
        )
    )

    assert "Sources:" in assistant_text
    assert "| Aspect | Details |" in assistant_text
    assert any(isinstance(event, TokenEvent) and "|" in event.token for event in captured)


def test_chat_service_keeps_non_comparative_output_unchanged(tmp_path) -> None:
    repository = ChatRepository(str(tmp_path / "chat.db"))
    conversation_id = repository.create_conversation("conv-general")
    repository.append_message(
        conversation_id=conversation_id,
        role="user",
        content="Summarize deployment safeguards",
        run_id="run-2",
    )
    service = ChatService(
        repository=repository,
        pipeline_runtime=_FakeRuntime("Deployment safeguards include canary rollout and rollback."),
    )
    captured: list[object] = []

    assistant_text = asyncio.run(
        service.run_message(
            run_id="run-2",
            conversation_id=conversation_id,
            content="Summarize deployment safeguards",
            emit=lambda event: _capture(event, captured),
        )
    )

    assert assistant_text == "Deployment safeguards include canary rollout and rollback."
    assert "| Aspect | Details |" not in assistant_text
