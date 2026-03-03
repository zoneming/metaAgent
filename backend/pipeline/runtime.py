from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.classifier import TaskClassifier
from backend.pipeline.contracts import PlanStep
from backend.pipeline.executor import PipelineExecutor
from backend.pipeline.planner import TaskPlanner
from backend.strategy.applier import RuntimeStrategyOverrides


@dataclass(frozen=True)
class RuntimeStreamEvent:
    type: str
    step: str | None = None
    token: str | None = None
    plan_steps: list[PlanStep] | None = None
    step_id: str | None = None
    agent_role: str | None = None
    status: Literal["queued", "running", "completed", "failed"] | None = None


class PipelineRuntime:
    def __init__(
        self,
        classifier: TaskClassifier,
        planner: TaskPlanner,
        executor: PipelineExecutor,
        model_policy: PipelineStageModelPolicy,
        max_history_messages: int = 8,
    ) -> None:
        self._classifier = classifier
        self._planner = planner
        self._executor = executor
        self._model_policy = model_policy
        self._max_history_messages = max_history_messages

    @property
    def model_policy(self) -> PipelineStageModelPolicy:
        return self._model_policy

    def execute_stream(
        self,
        *,
        user_request: str,
        context_messages: list[dict[str, str]] | None = None,
        emit_tokens: bool = True,
        strategy_overrides: RuntimeStrategyOverrides | None = None,
    ) -> tuple[list[RuntimeStreamEvent], str]:
        context_window = (context_messages or [])[-self._max_history_messages :]
        pipeline_request = self._compose_pipeline_request(user_request, context_window)
        overrides = strategy_overrides

        events: list[RuntimeStreamEvent] = [RuntimeStreamEvent(type="step_started", step="classify")]
        classification = self._classifier.classify(
            pipeline_request,
            model_policy_override=overrides.model_policy if overrides else None,
        )
        events.append(RuntimeStreamEvent(type="step_completed", step="classify"))

        events.append(RuntimeStreamEvent(type="step_started", step="plan"))
        plan = self._planner.plan(
            pipeline_request,
            classification,
            model_policy_override=overrides.model_policy if overrides else None,
            retrieval_depth_override=overrides.retrieval_depth if overrides else None,
            verification_level_override=overrides.verification_level if overrides else None,
            feedback_signal_override=overrides.feedback_signal if overrides else None,
        )
        events.append(RuntimeStreamEvent(type="step_completed", step="plan"))
        events.append(RuntimeStreamEvent(type="plan_ready", plan_steps=plan.steps))
        for step in plan.steps:
            events.append(
                RuntimeStreamEvent(
                    type="plan_step_status",
                    step_id=step.step_id,
                    agent_role=step.agent_role,
                    status="queued",
                )
            )

        events.append(RuntimeStreamEvent(type="step_started", step="execute"))
        result = self._executor.execute(
            pipeline_request,
            plan,
            model_policy_override=overrides.model_policy if overrides else None,
            on_step_status=lambda step_id, agent_role, status: events.append(
                RuntimeStreamEvent(
                    type="plan_step_status",
                    step_id=step_id,
                    agent_role=agent_role,
                    status=status,
                )
            ),
        )
        if not result.success:
            error = next((step.error for step in result.step_results if step.error), "Pipeline execution failed")
            raise RuntimeError(error)
        events.append(RuntimeStreamEvent(type="step_completed", step="execute"))

        assistant_text = self._extract_assistant_text(result, user_request)
        events.append(RuntimeStreamEvent(type="step_started", step="assistant_generation"))
        if emit_tokens:
            for token in assistant_text.split():
                events.append(RuntimeStreamEvent(type="token", token=token))
        events.append(RuntimeStreamEvent(type="step_completed", step="assistant_generation"))

        return events, assistant_text

    @staticmethod
    def _compose_pipeline_request(user_request: str, context_messages: list[dict[str, str]]) -> str:
        if not context_messages:
            return user_request

        history_lines = [
            f"{message['role']}: {message['content']}"
            for message in context_messages
            if message.get("role") and message.get("content")
        ]
        return (
            "Conversation history:\n"
            + "\n".join(history_lines)
            + "\n\nCurrent user request:\n"
            + user_request
        )

    @staticmethod
    def _extract_assistant_text(result, user_request: str) -> str:
        for step_result in reversed(result.step_results):
            output = step_result.output or {}
            for key in ("assistant_response", "response", "content", "text"):
                value = output.get(key)
                if isinstance(value, str) and value.strip():
                    return value

        return f"Echo: {user_request}"
