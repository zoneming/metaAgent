from __future__ import annotations

from backend.llm.client import LLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.contracts import TaskClassification


class TaskClassifier:
    def __init__(self, llm_client: LLMClient, model_policy: PipelineStageModelPolicy) -> None:
        self._llm_client = llm_client
        self._model_policy = model_policy

    def classify(
        self,
        user_request: str,
        model_policy_override: PipelineStageModelPolicy | None = None,
    ) -> TaskClassification:
        active_policy = model_policy_override or self._model_policy
        selected_model = active_policy.for_classifier()
        response = self._llm_client.complete_json(
            prompt=(
                "Classify user request into one task type: "
                "research, implementation, analysis, operations, general. "
                f"Request: {user_request}"
            ),
            model=selected_model.model_key,
            fallback_models=selected_model.fallback_models,
        )
        return TaskClassification.model_validate(response)
