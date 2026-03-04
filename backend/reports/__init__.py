from __future__ import annotations

from backend.reports.contracts import ComparativeTable, ComparativeTableColumn, ComparativeTableRow
from backend.reports.tables import (
    append_comparative_table_if_applicable,
    build_comparative_table_from_text,
    render_markdown_table,
)

__all__ = [
    "ComparativeTable",
    "ComparativeTableColumn",
    "ComparativeTableRow",
    "append_comparative_table_if_applicable",
    "build_comparative_table_from_text",
    "render_markdown_table",
]
