from __future__ import annotations

from pydantic import BaseModel, Field, ValidationError

from backend.evaluation.contracts import CriticBand, CriticEvaluation
from backend.llm.client import LLMClient
from backend.llm.model_policy import PipelineStageModelPolicy


class _CriticResponse(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    band: CriticBand
    rationale: str = Field(min_length=1)
    subscores: dict[str, float] = Field(default_factory=dict)


class CriticEvaluator:
    def __init__(self, llm_client: LLMClient, model_policy: PipelineStageModelPolicy) -> None:
        self._llm_client = llm_client
        self._model_policy = model_policy

    def evaluate(self, *, user_request: str, assistant_response: str) -> CriticEvaluation:
        selection = self._model_policy.for_critic()
        try:
            payload = self._llm_client.complete_json(
                prompt=self._build_prompt(
                    user_request=user_request,
                    assistant_response=assistant_response,
                ),
                model=selection.model_key,
                fallback_models=selection.fallback_models,
            )
            normalized = _CriticResponse.model_validate(payload)
            return CriticEvaluation(
                available=True,
                score=normalized.score,
                confidence=normalized.confidence,
                band=normalized.band,
                rationale=normalized.rationale,
                subscores=normalized.subscores,
                error_code=None,
            )
        except (ValidationError, ValueError, TypeError, RuntimeError):
            return CriticEvaluation.unavailable()

    @staticmethod
    def _build_prompt(*, user_request: str, assistant_response: str) -> str:
        return (
            "Evaluate the assistant response using a strict rubric. "
            "Return JSON with keys: score (0..1), confidence (0..1), "
            "band (strong|adequate|weak), rationale (non-empty string), "
            "subscores (object of rubric dimensions to 0..1).\n\n"
            f"User request:\n{user_request}\n\n"
            f"Assistant response:\n{assistant_response}"
        )

