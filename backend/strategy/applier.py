from __future__ import annotations

from dataclasses import dataclass

from backend.llm.model_policy import PipelineStageModelPolicy
from backend.strategy.contracts import FeedbackSignal, StrategySnapshot


@dataclass(frozen=True)
class RuntimeStrategyOverrides:
    strategy_version: int | None
    retrieval_depth: int | None
    verification_level: str | None
    feedback_signal: FeedbackSignal | None
    model_policy: PipelineStageModelPolicy


def apply_strategy_snapshot(
    *,
    baseline_policy: PipelineStageModelPolicy,
    snapshot: StrategySnapshot | None,
) -> RuntimeStrategyOverrides:
    if snapshot is None:
        return RuntimeStrategyOverrides(
            strategy_version=None,
            retrieval_depth=None,
            verification_level=None,
            feedback_signal=None,
            model_policy=baseline_policy.model_copy(deep=True),
        )

    policy = baseline_policy.model_copy(
        update={
            "executor_model": snapshot.executor_model,
            "critic_model": snapshot.critic_model,
        },
        deep=True,
    )
    return RuntimeStrategyOverrides(
        strategy_version=snapshot.version,
        retrieval_depth=snapshot.retrieval_depth,
        verification_level=snapshot.verification_level,
        feedback_signal=None,
        model_policy=policy,
    )
