from __future__ import annotations

from pydantic import ValidationError

from backend.llm.client import LLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.contracts import ExecutionPlan, TaskClassification


class TaskPlanner:
    def __init__(self, llm_client: LLMClient, model_policy: PipelineStageModelPolicy) -> None:
        self._llm_client = llm_client
        self._model_policy = model_policy

    def plan(self, user_request: str, classification: TaskClassification) -> ExecutionPlan:
        selected_model = self._model_policy.for_planner()
        response = self._llm_client.complete_json(
            prompt=(
                "Build an ordered list of execution steps with fields: step_id, "
                "agent_role, goal, tool_hints. "
                f"Task type: {classification.task_type}. Request: {user_request}"
            ),
            model=selected_model.model_key,
            fallback_models=selected_model.fallback_models,
        )

        try:
            return ExecutionPlan.model_validate(response)
        except ValidationError:
            repair_response = self._llm_client.complete_json(
                prompt=(
                    "Repair this JSON into schema {steps:[{step_id,agent_role,goal,tool_hints}]}. "
                    f"JSON: {response}"
                ),
                model=selected_model.model_key,
                fallback_models=selected_model.fallback_models,
            )
            try:
                return ExecutionPlan.model_validate(repair_response)
            except ValidationError as exc:
                raise ValueError(
                    "Unable to build a valid execution plan. Please try again."
                ) from exc
