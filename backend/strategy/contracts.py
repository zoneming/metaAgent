from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


VerificationLevel = Literal["minimal", "standard", "strict"]


class StrategyFieldChange(BaseModel):
    field: str
    before: object | None = None
    after: object | None = None


class StrategySnapshot(BaseModel):
    conversation_id: str
    version: int = Field(ge=1)
    retrieval_depth: int = Field(ge=1, le=12)
    executor_model: str
    critic_model: str | None = None
    verification_level: VerificationLevel
    rationale: str
    effective_at: str
    created_at: str | None = None


class StrategyDelta(BaseModel):
    from_version: int
    to_version: int
    changes: list[StrategyFieldChange] = Field(default_factory=list)


class StrategyUpdateRecord(BaseModel):
    conversation_id: str
    from_version: int = Field(ge=1)
    to_version: int = Field(ge=1)
    trigger_window_size: int = Field(ge=1)
    trigger_ewma: float = Field(ge=0.0, le=1.0)
    changed_fields: list[StrategyFieldChange] = Field(default_factory=list)
    rationale: str
    created_at: str | None = None
    latest_quality_rowid: int | None = None


class RunQualityPoint(BaseModel):
    run_id: str
    score: float = Field(ge=0.0, le=1.0)
    available: bool
    created_at: str


class FeedbackSignal(BaseModel):
    strictness_shift: int = Field(ge=-1, le=1, default=0)
    source_penalties: dict[str, float] = Field(default_factory=dict)
    negative_count: int = 0
    positive_count: int = 0


class StrategyUpdateResult(BaseModel):
    applied: bool
    reason: str
    current_version: int
    new_version: int | None = None
    trigger_window_size: int = 0
    trigger_ewma: float | None = None
    delta: StrategyDelta | None = None
