from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class CriticBand(StrEnum):
    STRONG = "strong"
    ADEQUATE = "adequate"
    WEAK = "weak"
    UNAVAILABLE = "unavailable"


class CriticEvaluation(BaseModel):
    available: bool
    score: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    band: CriticBand
    rationale: str
    subscores: dict[str, float] = Field(default_factory=dict)
    error_code: str | None = None

    @classmethod
    def unavailable(
        cls,
        *,
        error_code: str = "evaluation_unavailable",
        rationale: str = "Critic evaluation unavailable.",
    ) -> "CriticEvaluation":
        return cls(
            available=False,
            score=None,
            confidence=None,
            band=CriticBand.UNAVAILABLE,
            rationale=rationale,
            subscores={},
            error_code=error_code,
        )

