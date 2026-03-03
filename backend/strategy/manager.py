from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from backend.chat.repository import ChatRepository
from backend.evaluation.contracts import CriticEvaluation
from backend.strategy.contracts import (
    StrategyDelta,
    StrategyFieldChange,
    StrategySnapshot,
    StrategyUpdateRecord,
    StrategyUpdateResult,
)


def _utc_now() -> str:
    return datetime.now(tz=UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass(slots=True)
class StrategyManager:
    repository: ChatRepository
    min_samples: int = 4
    low_quality_threshold: float = 0.45
    ewma_alpha: float = 0.4
    cooldown_runs: int = 5
    default_retrieval_depth: int = 3
    max_retrieval_depth: int = 6
    executor_model_ladder: list[str] | None = None
    verification_level_ladder: list[str] | None = None

    def __post_init__(self) -> None:
        if self.executor_model_ladder is None:
            self.executor_model_ladder = ["executor-model", "executor-model-pro"]
        if self.verification_level_ladder is None:
            self.verification_level_ladder = ["minimal", "standard", "strict"]

    def observe_run(
        self,
        *,
        conversation_id: str,
        run_id: str,
        evaluation: CriticEvaluation,
    ) -> StrategyUpdateResult:
        # Run data has already been persisted by ChatService; this method only drives adaptation.
        _ = (run_id, evaluation)
        return self.maybe_update_strategy(conversation_id=conversation_id)

    def maybe_update_strategy(self, *, conversation_id: str) -> StrategyUpdateResult:
        current = self._ensure_base_strategy(conversation_id)
        window = self.repository.list_recent_quality_window(conversation_id, limit=self.min_samples)
        if len(window) < self.min_samples:
            return StrategyUpdateResult(
                applied=False,
                reason="insufficient_samples",
                current_version=current.version,
                trigger_window_size=len(window),
            )

        ewma = self._calculate_ewma([point.score for point in window])
        if ewma >= self.low_quality_threshold:
            return StrategyUpdateResult(
                applied=False,
                reason="trend_healthy",
                current_version=current.version,
                trigger_window_size=len(window),
                trigger_ewma=ewma,
            )

        latest_update = self.repository.get_latest_strategy_update(conversation_id)
        if latest_update is not None and latest_update.latest_quality_rowid is not None:
            new_points = self.repository.count_recent_quality_points_after_rowid(
                conversation_id=conversation_id,
                rowid=int(latest_update.latest_quality_rowid),
            )
            if new_points < self.cooldown_runs:
                return StrategyUpdateResult(
                    applied=False,
                    reason="cooldown_active",
                    current_version=current.version,
                    trigger_window_size=len(window),
                    trigger_ewma=ewma,
                )

        candidate, delta_fields = self._bounded_candidate(current)
        if not delta_fields:
            return StrategyUpdateResult(
                applied=False,
                reason="no_bounded_delta",
                current_version=current.version,
                trigger_window_size=len(window),
                trigger_ewma=ewma,
            )

        persisted = self.repository.create_strategy_version(candidate)
        self.repository.append_strategy_update(
            StrategyUpdateRecord(
                conversation_id=conversation_id,
                from_version=current.version,
                to_version=persisted.version,
                trigger_window_size=len(window),
                trigger_ewma=ewma,
                changed_fields=delta_fields,
                rationale=persisted.rationale,
                latest_quality_rowid=self.repository.get_latest_quality_rowid(conversation_id),
            )
        )

        return StrategyUpdateResult(
            applied=True,
            reason="adapted_low_quality_trend",
            current_version=current.version,
            new_version=persisted.version,
            trigger_window_size=len(window),
            trigger_ewma=ewma,
            delta=StrategyDelta(
                from_version=current.version,
                to_version=persisted.version,
                changes=delta_fields,
            ),
        )

    def _ensure_base_strategy(self, conversation_id: str) -> StrategySnapshot:
        current = self.repository.get_latest_strategy(conversation_id)
        if current is not None:
            return current

        initial = StrategySnapshot(
            conversation_id=conversation_id,
            version=1,
            retrieval_depth=self.default_retrieval_depth,
            executor_model=self.executor_model_ladder[0],
            critic_model="critic-model",
            verification_level=self.verification_level_ladder[0],
            rationale="Initial bounded strategy baseline.",
            effective_at=_utc_now(),
        )
        return self.repository.create_strategy_version(initial)

    def _bounded_candidate(self, current: StrategySnapshot) -> tuple[StrategySnapshot, list[StrategyFieldChange]]:
        next_depth = min(current.retrieval_depth + 1, self.max_retrieval_depth)

        executor_index = self._safe_index(self.executor_model_ladder, current.executor_model)
        next_executor = self.executor_model_ladder[min(executor_index + 1, len(self.executor_model_ladder) - 1)]

        verification_index = self._safe_index(self.verification_level_ladder, current.verification_level)
        next_verification = self.verification_level_ladder[
            min(verification_index + 1, len(self.verification_level_ladder) - 1)
        ]

        changes: list[StrategyFieldChange] = []
        if next_depth != current.retrieval_depth:
            changes.append(
                StrategyFieldChange(
                    field="retrieval_depth",
                    before=current.retrieval_depth,
                    after=next_depth,
                )
            )
        if next_executor != current.executor_model:
            changes.append(
                StrategyFieldChange(
                    field="executor_model",
                    before=current.executor_model,
                    after=next_executor,
                )
            )
        if next_verification != current.verification_level:
            changes.append(
                StrategyFieldChange(
                    field="verification_level",
                    before=current.verification_level,
                    after=next_verification,
                )
            )

        candidate = current.model_copy(
            update={
                "version": current.version + 1,
                "retrieval_depth": next_depth,
                "executor_model": next_executor,
                "verification_level": next_verification,
                "rationale": "Low quality trend persisted; applying bounded adaptation.",
                "effective_at": _utc_now(),
                "created_at": None,
            }
        )
        return candidate, changes

    def _safe_index(self, values: list[str], value: str) -> int:
        try:
            return values.index(value)
        except ValueError:
            return 0

    def _calculate_ewma(self, values: list[float]) -> float:
        ewma = values[0]
        for value in values[1:]:
            ewma = self.ewma_alpha * value + (1 - self.ewma_alpha) * ewma
        return ewma
