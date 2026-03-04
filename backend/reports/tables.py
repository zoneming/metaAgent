from __future__ import annotations

import re

from backend.reports.contracts import ComparativeTable, ComparativeTableColumn, ComparativeTableRow

_COMPARATIVE_INTENT = (
    "compare",
    "comparison",
    "versus",
    " vs ",
    "tradeoff",
    "trade-off",
    "pros and cons",
    "advantages and disadvantages",
    "better than",
)

_BULLET_PREFIX = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")


def render_markdown_table(table: ComparativeTable, empty_cell: str = "—") -> str:
    headers = [column.label.strip() for column in table.columns]
    keys = [column.key for column in table.columns]

    lines = [
        "| " + " | ".join(_escape_markdown_cell(header) for header in headers) + " |",
        "| " + " | ".join("---" for _ in table.columns) + " |",
    ]

    for row in table.rows:
        cells = []
        for key in keys:
            raw_value = row.cells.get(key)
            normalized = _normalize_cell(raw_value, empty_cell)
            cells.append(_escape_markdown_cell(normalized))
        lines.append("| " + " | ".join(cells) + " |")

    return "\n".join(lines)


def append_comparative_table_if_applicable(user_request: str, assistant_text: str) -> str:
    if not is_comparative_intent(user_request):
        return assistant_text
    if _contains_markdown_table(assistant_text):
        return assistant_text

    table = build_comparative_table_from_text(assistant_text)
    if not table.rows:
        return assistant_text
    return f"{assistant_text.rstrip()}\n\n{render_markdown_table(table)}"


def is_comparative_intent(user_request: str) -> bool:
    lowered = f" {user_request.lower()} "
    return any(term in lowered for term in _COMPARATIVE_INTENT)


def build_comparative_table_from_text(assistant_text: str) -> ComparativeTable:
    rows: list[ComparativeTableRow] = []
    raw_lines = [line.strip() for line in assistant_text.splitlines() if line.strip()]

    bullet_lines = []
    for line in raw_lines:
        if _BULLET_PREFIX.match(line):
            bullet_lines.append(_BULLET_PREFIX.sub("", line, count=1).strip())

    if bullet_lines:
        for index, line in enumerate(bullet_lines, start=1):
            aspect, detail = _split_aspect_detail(line, default_aspect=f"Point {index}")
            rows.append(ComparativeTableRow(label=f"row-{index}", cells={"aspect": aspect, "details": detail}))
    else:
        sentence_candidates = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", assistant_text.strip())
            if sentence.strip()
        ]
        for index, sentence in enumerate(sentence_candidates[:4], start=1):
            aspect, detail = _split_aspect_detail(sentence, default_aspect=f"Point {index}")
            rows.append(ComparativeTableRow(label=f"row-{index}", cells={"aspect": aspect, "details": detail}))

    return ComparativeTable(
        columns=[
            ComparativeTableColumn(key="aspect", label="Aspect"),
            ComparativeTableColumn(key="details", label="Details"),
        ],
        rows=rows,
    )


def _split_aspect_detail(line: str, default_aspect: str) -> tuple[str, str]:
    if ":" in line:
        left, right = line.split(":", 1)
        aspect = left.strip() or default_aspect
        detail = right.strip() or "—"
        return aspect, detail
    return default_aspect, line.strip() or "—"


def _normalize_cell(value: str | None, empty_cell: str) -> str:
    if value is None:
        return empty_cell
    stripped = value.strip()
    if not stripped:
        return empty_cell
    return stripped


def _escape_markdown_cell(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\r\n", "\n")
        .replace("\n", "<br>")
    )


def _contains_markdown_table(text: str) -> bool:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        return False
    for index in range(len(lines) - 1):
        if lines[index].startswith("|") and set(lines[index + 1].replace("|", "").replace("-", "").replace(" ", "")) == set():
            return True
    return False
