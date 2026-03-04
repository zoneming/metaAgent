from __future__ import annotations

from pydantic import BaseModel, Field


class ComparativeTableColumn(BaseModel):
    key: str = Field(min_length=1)
    label: str = Field(min_length=1)


class ComparativeTableRow(BaseModel):
    label: str = Field(min_length=1)
    cells: dict[str, str | None] = Field(default_factory=dict)


class ComparativeTable(BaseModel):
    columns: list[ComparativeTableColumn] = Field(min_length=1)
    rows: list[ComparativeTableRow] = Field(default_factory=list)
