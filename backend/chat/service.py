from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Protocol

from backend.chat.repository import ChatRepository
from backend.evaluation.contracts import CriticEvaluation
from backend.events.schema import (
    DoneEvent,
    EvaluationCompletedEvent,
    PlanReadyEvent,
    PlanReadyStep,
    PlanStepStatusEvent,
    StepCompletedEvent,
    StepStartedEvent,
    StrategyUpdatedEvent,
    StrategyUpdatedField,
    TokenEvent,
)
from backend.knowledge.retrieve import EvidenceRecord
from backend.pipeline.runtime import PipelineRuntime, RuntimeStreamEvent
from backend.reports.tables import append_comparative_table_if_applicable
from backend.strategy.applier import apply_strategy_snapshot
from backend.strategy.manager import StrategyManager


EmitEvent = Callable[[object], Awaitable[None]]


class EvidenceResolver(Protocol):
    def __call__(self, *, conversation_id: str, user_request: str) -> list[EvidenceRecord]: ...


class CitationFormatter(Protocol):
    def __call__(self, answer_text: str, evidence: list[EvidenceRecord]) -> str: ...


class CriticEvaluatorPort(Protocol):
    def evaluate(self, *, user_request: str, assistant_response: str) -> CriticEvaluation: ...


class ChatService:
    def __init__(
        self,
        repository: ChatRepository,
        pipeline_runtime: PipelineRuntime,
        max_history_messages: int = 8,
        evidence_resolver: EvidenceResolver | None = None,
        citation_formatter: CitationFormatter | None = None,
        critic_evaluator: CriticEvaluatorPort | None = None,
        strategy_manager: StrategyManager | None = None,
    ) -> None:
        self._repository = repository
        self._pipeline_runtime = pipeline_runtime
        self._max_history_messages = max_history_messages
        self._evidence_resolver = evidence_resolver
        self._citation_formatter = citation_formatter
        self._critic_evaluator = critic_evaluator
        self._strategy_manager = strategy_manager

    async def run_message(
        self,
        *,
        run_id: str,
        conversation_id: str,
        content: str,
        emit: EmitEvent,
    ) -> str:
        context_messages = self._load_context_messages(conversation_id, run_id)
        strategy_overrides = apply_strategy_snapshot(
            baseline_policy=self._pipeline_runtime.model_policy,
            snapshot=self._repository.get_latest_strategy(conversation_id),
        )
        if self._strategy_manager is not None:
            strategy_overrides = replace(
                strategy_overrides,
                feedback_signal=self._strategy_manager.build_feedback_signal(conversation_id=conversation_id),
            )
        events, assistant_text = self._pipeline_runtime.execute_stream(
            user_request=content,
            context_messages=context_messages,
            emit_tokens=False,
            strategy_overrides=strategy_overrides,
        )

        for event in events:
            await self._emit_runtime_event(
                event=event,
                run_id=run_id,
                conversation_id=conversation_id,
                emit=emit,
            )

        if self._evidence_resolver is not None and self._citation_formatter is not None:
            evidence = self._evidence_resolver(
                conversation_id=conversation_id,
                user_request=content,
            )
            assistant_text = self._citation_formatter(assistant_text, evidence)

        assistant_text = append_comparative_table_if_applicable(
            user_request=content,
            assistant_text=assistant_text,
        )

        if self._critic_evaluator is not None:
            evaluation = CriticEvaluation.unavailable()
            try:
                evaluation = self._critic_evaluator.evaluate(
                    user_request=content,
                    assistant_response=assistant_text,
                )
            except Exception:
                # Critic is best-effort and must never block the user-facing response path.
                evaluation = CriticEvaluation.unavailable()
        else:
            evaluation = CriticEvaluation.unavailable()

        for token in assistant_text.split():
            await emit(
                TokenEvent(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    token=token,
                )
            )

        self._repository.append_run_evaluation(
            conversation_id=conversation_id,
            run_id=run_id,
            evaluation=evaluation,
        )
        strategy_update = None
        if self._strategy_manager is not None:
            strategy_update = self._strategy_manager.observe_run(
                conversation_id=conversation_id,
                run_id=run_id,
                evaluation=evaluation,
            )
        await emit(
            EvaluationCompletedEvent(
                run_id=run_id,
                conversation_id=conversation_id,
                available=evaluation.available,
                score=evaluation.score,
                confidence=evaluation.confidence,
                band=evaluation.band.value,
                rationale=evaluation.rationale,
                subscores=evaluation.subscores,
                error_code=evaluation.error_code,
            )
        )
        if (
            strategy_update is not None
            and strategy_update.applied
            and strategy_update.delta is not None
            and strategy_update.new_version is not None
        ):
            await emit(
                StrategyUpdatedEvent(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    from_version=strategy_update.delta.from_version,
                    to_version=strategy_update.delta.to_version,
                    reason=strategy_update.reason,
                    changed_fields=[
                        StrategyUpdatedField(
                            field=change.field,
                            before=change.before,
                            after=change.after,
                        )
                        for change in strategy_update.delta.changes
                    ],
                )
            )

        await emit(DoneEvent(run_id=run_id, conversation_id=conversation_id))
        self._repository.append_message(
            conversation_id=conversation_id,
            role="assistant",
            content=assistant_text,
            run_id=run_id,
        )
        return assistant_text

    def _load_context_messages(self, conversation_id: str, run_id: str) -> list[dict[str, str]]:
        history = self._repository.list_messages_window(
            conversation_id=conversation_id,
            max_messages=self._max_history_messages + 1,
        )

        if history:
            latest = history[-1]
            if latest.get("run_id") == run_id and latest.get("role") == "user":
                history = history[:-1]

        return [
            {
                "role": str(message["role"]),
                "content": str(message["content"]),
            }
            for message in history
        ]

    @staticmethod
    async def _emit_runtime_event(
        *,
        event: RuntimeStreamEvent,
        run_id: str,
        conversation_id: str,
        emit: EmitEvent,
    ) -> None:
        if event.type == "step_started" and event.step:
            await emit(
                StepStartedEvent(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    step=event.step,
                )
            )
            return

        if event.type == "step_completed" and event.step:
            await emit(
                StepCompletedEvent(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    step=event.step,
                )
            )
            return

        if event.type == "plan_ready":
            await emit(
                PlanReadyEvent(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    steps=[
                        PlanReadyStep(
                            step_id=step.step_id,
                            agent_role=step.agent_role,
                            goal=step.goal,
                            tool_hints=step.tool_hints,
                        )
                        for step in event.plan_steps or []
                    ],
                )
            )
            return

        if (
            event.type == "plan_step_status"
            and event.step_id
            and event.agent_role
            and event.status is not None
        ):
            await emit(
                PlanStepStatusEvent(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    step_id=event.step_id,
                    agent_role=event.agent_role,
                    status=event.status,
                )
            )
            return

        if event.type == "token" and event.token:
            await emit(
                TokenEvent(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    token=event.token,
                )
            )
