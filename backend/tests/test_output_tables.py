from __future__ import annotations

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
    assert all(line.count("|") == 8 for line in rendered.splitlines())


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
