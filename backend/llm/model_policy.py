from __future__ import annotations

from pydantic import BaseModel, Field


class StageModelSelection(BaseModel):
    model_key: str
    fallback_models: list[str] = Field(default_factory=list)


class PipelineStageModelPolicy(BaseModel):
    classifier_model: str
    planner_model: str
    executor_model: str
    critic_model: str | None = None
    classifier_fallbacks: list[str] = Field(default_factory=list)
    planner_fallbacks: list[str] = Field(default_factory=list)
    executor_fallbacks: list[str] = Field(default_factory=list)
    critic_fallbacks: list[str] = Field(default_factory=list)

    def for_classifier(self) -> StageModelSelection:
        return StageModelSelection(
            model_key=self.classifier_model,
            fallback_models=list(self.classifier_fallbacks),
        )

    def for_planner(self) -> StageModelSelection:
        return StageModelSelection(
            model_key=self.planner_model,
            fallback_models=list(self.planner_fallbacks),
        )

    def for_executor(self) -> StageModelSelection:
        return StageModelSelection(
            model_key=self.executor_model,
            fallback_models=list(self.executor_fallbacks),
        )

    def for_critic(self) -> StageModelSelection:
        model_key = self.critic_model or self.executor_model
        return StageModelSelection(
            model_key=model_key,
            fallback_models=list(self.critic_fallbacks),
        )
