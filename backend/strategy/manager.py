from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from backend.chat.repository import ChatRepository
from backend.evaluation.contracts import CriticEvaluation
from backend.strategy.contracts import (
    FeedbackSignal,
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
    feedback_window: int = 20
    feedback_decay: float = 0.85
    max_source_penalty: float = 0.6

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
        feedback_signal = self.build_feedback_signal(conversation_id=conversation_id)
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
            relaxed = self._bounded_relaxation_candidate(current=current, feedback_signal=feedback_signal)
            if relaxed is not None:
                persisted, delta_fields = relaxed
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
                    reason="positive_feedback_relaxation",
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

        candidate, delta_fields = self._bounded_candidate(current, feedback_signal)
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

    def build_feedback_signal(self, *, conversation_id: str) -> FeedbackSignal:
        feedback_window = self.repository.list_feedback_window(
            conversation_id=conversation_id,
            limit=self.feedback_window,
        )
        if not feedback_window:
            return FeedbackSignal()

        strictness_score = 0.0
        source_penalties: dict[str, float] = {}
        negative_count = 0
        positive_count = 0
        total = len(feedback_window)

        for index, item in enumerate(feedback_window):
            recency = self.feedback_decay ** (total - index - 1)
            if item.feedback_type == "good_result":
                positive_count += 1
                strictness_score -= 0.45 * recency
                continue

            if item.feedback_type in {"source_unreliable", "answer_incorrect", "missed_user_constraint"}:
                negative_count += 1
                strictness_score += 0.55 * recency

            if item.feedback_type == "source_unreliable":
                self._apply_source_penalty(
                    source_penalties,
                    item.source_domain,
                    item.source_url,
                    item.note,
                    recency,
                )

        strictness_shift = 0
        if strictness_score >= 0.35:
            strictness_shift = 1
        elif strictness_score <= -0.35:
            strictness_shift = -1

        return FeedbackSignal(
            strictness_shift=strictness_shift,
            source_penalties=source_penalties,
            negative_count=negative_count,
            positive_count=positive_count,
        )

    def _apply_source_penalty(
        self,
        penalties: dict[str, float],
        source_domain: str | None,
        source_url: str | None,
        note: str | None,
        recency_weight: float,
    ) -> None:
        raw_penalty = min(self.max_source_penalty, 0.2 * recency_weight)
        if source_domain:
            key = f"domain:{source_domain.lower()}"
            penalties[key] = min(self.max_source_penalty, penalties.get(key, 0.0) + raw_penalty)
        if source_url:
            key = f"url:{source_url}"
            penalties[key] = min(self.max_source_penalty, penalties.get(key, 0.0) + raw_penalty)
        if note:
            for token in re.findall(r"[a-z0-9_]{4,}", note.lower())[:3]:
                key = f"topic:{token}"
                penalties[key] = min(self.max_source_penalty, penalties.get(key, 0.0) + (raw_penalty / 2))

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

    def _bounded_candidate(
        self,
        current: StrategySnapshot,
        feedback_signal: FeedbackSignal,
    ) -> tuple[StrategySnapshot, list[StrategyFieldChange]]:
        shift = 1 + feedback_signal.strictness_shift
        next_depth = min(max(current.retrieval_depth + shift, self.default_retrieval_depth), self.max_retrieval_depth)

        executor_index = self._safe_index(self.executor_model_ladder, current.executor_model)
        next_executor = self.executor_model_ladder[min(executor_index + 1, len(self.executor_model_ladder) - 1)]

        verification_index = self._safe_index(self.verification_level_ladder, current.verification_level)
        next_verification = self.verification_level_ladder[min(max(verification_index + shift, 0), len(self.verification_level_ladder) - 1)]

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

    def _bounded_relaxation_candidate(
        self,
        *,
        current: StrategySnapshot,
        feedback_signal: FeedbackSignal,
    ) -> tuple[StrategySnapshot, list[StrategyFieldChange]] | None:
        if feedback_signal.strictness_shift >= 0:
            return None

        next_depth = max(current.retrieval_depth - 1, self.default_retrieval_depth)
        verification_index = self._safe_index(self.verification_level_ladder, current.verification_level)
        next_verification = self.verification_level_ladder[max(verification_index - 1, 0)]

        changes: list[StrategyFieldChange] = []
        if next_depth != current.retrieval_depth:
            changes.append(
                StrategyFieldChange(
                    field="retrieval_depth",
                    before=current.retrieval_depth,
                    after=next_depth,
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
        if not changes:
            return None

        candidate = current.model_copy(
            update={
                "version": current.version + 1,
                "retrieval_depth": next_depth,
                "verification_level": next_verification,
                "rationale": "Strong trend + positive feedback; applying bounded relaxation.",
                "effective_at": _utc_now(),
                "created_at": None,
            }
        )
        return self.repository.create_strategy_version(candidate), changes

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
