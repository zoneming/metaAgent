from pathlib import Path

from backend.chat.repository import ChatRepository
from backend.evaluation.contracts import CriticBand, CriticEvaluation
from backend.strategy.contracts import (
    FeedbackSignal,
    StrategyFieldChange,
    StrategySnapshot,
    StrategyUpdateRecord,
)
from backend.strategy.manager import StrategyManager


def _repo(tmp_path: Path) -> ChatRepository:
    db_path = tmp_path / "strategy.db"
    return ChatRepository(str(db_path))


def test_strategy_persistence_stores_immutable_versions(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-strategy")

    version_1 = StrategySnapshot(
        conversation_id=conversation_id,
        version=1,
        retrieval_depth=3,
        executor_model="executor-model",
        critic_model="critic-model",
        verification_level="minimal",
        rationale="Baseline strategy.",
        effective_at="2026-03-03T00:00:00Z",
    )
    version_2 = version_1.model_copy(
        update={
            "version": 2,
            "retrieval_depth": 4,
            "verification_level": "standard",
            "rationale": "Increase grounding after weak trend.",
            "effective_at": "2026-03-03T01:00:00Z",
        }
    )

    repository.create_strategy_version(version_1)
    repository.create_strategy_version(version_2)

    latest = repository.get_latest_strategy(conversation_id)
    assert latest is not None
    assert latest.version == 2
    assert latest.retrieval_depth == 4

    all_versions = repository.list_strategy_versions(conversation_id)
    assert [entry.version for entry in all_versions] == [1, 2]
    assert all_versions[0].retrieval_depth == 3
    assert all_versions[0].verification_level == "minimal"


def test_strategy_versioning_records_update_audit_fields(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-audit")

    repository.create_strategy_version(
        StrategySnapshot(
            conversation_id=conversation_id,
            version=1,
            retrieval_depth=3,
            executor_model="executor-model",
            critic_model="critic-model",
            verification_level="minimal",
            rationale="Baseline strategy.",
            effective_at="2026-03-03T00:00:00Z",
        )
    )
    repository.create_strategy_version(
        StrategySnapshot(
            conversation_id=conversation_id,
            version=2,
            retrieval_depth=4,
            executor_model="executor-model-pro",
            critic_model="critic-model",
            verification_level="standard",
            rationale="Elevate quality safeguards.",
            effective_at="2026-03-03T02:00:00Z",
        )
    )

    repository.append_strategy_update(
        StrategyUpdateRecord(
            conversation_id=conversation_id,
            from_version=1,
            to_version=2,
            trigger_window_size=4,
            trigger_ewma=0.41,
            changed_fields=[
                StrategyFieldChange(field="retrieval_depth", before=3, after=4),
                StrategyFieldChange(
                    field="executor_model",
                    before="executor-model",
                    after="executor-model-pro",
                ),
            ],
            rationale="Sustained weak outcomes.",
            created_at="2026-03-03T02:00:00Z",
        )
    )

    updates = repository.list_strategy_updates(conversation_id)
    assert len(updates) == 1
    update = updates[0]
    assert update.from_version == 1
    assert update.to_version == 2
    assert update.trigger_window_size == 4
    assert update.changed_fields[0].field == "retrieval_depth"
    assert update.changed_fields[0].before == 3
    assert update.changed_fields[0].after == 4


def test_strategy_persistence_reads_recent_trend_window_in_order(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-trend")

    for index, score in enumerate([0.72, 0.58, 0.43], start=1):
        repository.append_run_evaluation(
            conversation_id=conversation_id,
            run_id=f"run-{index}",
            evaluation=CriticEvaluation(
                available=True,
                score=score,
                confidence=0.7,
                band=CriticBand.ADEQUATE if score >= 0.5 else CriticBand.WEAK,
                rationale="Trend sample",
                subscores={"overall": score},
            ),
        )

    window = repository.list_recent_quality_window(conversation_id, limit=3)
    assert [entry.run_id for entry in window] == ["run-1", "run-2", "run-3"]
    assert [entry.score for entry in window] == [0.72, 0.58, 0.43]


def test_trend_gate_updates_strategy_only_after_minimum_low_window(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-trend-gate")
    manager = StrategyManager(
        repository=repository,
        min_samples=4,
        low_quality_threshold=0.5,
        ewma_alpha=0.4,
        cooldown_runs=3,
    )

    for index, score in enumerate([0.36, 0.32, 0.29], start=1):
        repository.append_run_evaluation(
            conversation_id=conversation_id,
            run_id=f"warmup-{index}",
            evaluation=CriticEvaluation(
                available=True,
                score=score,
                confidence=0.8,
                band=CriticBand.WEAK,
                rationale="weak sample",
                subscores={"overall": score},
            ),
        )

    blocked = manager.maybe_update_strategy(conversation_id=conversation_id)
    assert blocked.applied is False
    assert blocked.reason == "insufficient_samples"

    repository.append_run_evaluation(
        conversation_id=conversation_id,
        run_id="warmup-4",
        evaluation=CriticEvaluation(
            available=True,
            score=0.27,
            confidence=0.8,
            band=CriticBand.WEAK,
            rationale="weak sample",
            subscores={"overall": 0.27},
        ),
    )
    applied = manager.maybe_update_strategy(conversation_id=conversation_id)
    assert applied.applied is True
    assert applied.new_version == 2
    assert applied.trigger_window_size == 4


def test_cooldown_blocks_updates_until_enough_new_runs(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-cooldown")
    manager = StrategyManager(
        repository=repository,
        min_samples=4,
        low_quality_threshold=0.5,
        ewma_alpha=0.5,
        cooldown_runs=3,
    )

    for index, score in enumerate([0.25, 0.24, 0.26, 0.27], start=1):
        repository.append_run_evaluation(
            conversation_id=conversation_id,
            run_id=f"run-{index}",
            evaluation=CriticEvaluation(
                available=True,
                score=score,
                confidence=0.8,
                band=CriticBand.WEAK,
                rationale="weak sample",
                subscores={"overall": score},
            ),
        )

    first = manager.maybe_update_strategy(conversation_id=conversation_id)
    assert first.applied is True
    assert first.new_version == 2

    for index, score in enumerate([0.28, 0.26], start=5):
        repository.append_run_evaluation(
            conversation_id=conversation_id,
            run_id=f"run-{index}",
            evaluation=CriticEvaluation(
                available=True,
                score=score,
                confidence=0.8,
                band=CriticBand.WEAK,
                rationale="weak sample",
                subscores={"overall": score},
            ),
        )

    blocked = manager.maybe_update_strategy(conversation_id=conversation_id)
    assert blocked.applied is False
    assert blocked.reason == "cooldown_active"

    repository.append_run_evaluation(
        conversation_id=conversation_id,
        run_id="run-7",
        evaluation=CriticEvaluation(
            available=True,
            score=0.22,
            confidence=0.8,
            band=CriticBand.WEAK,
            rationale="weak sample",
            subscores={"overall": 0.22},
        ),
    )
    second = manager.maybe_update_strategy(conversation_id=conversation_id)
    assert second.applied is True
    assert second.new_version == 3


def test_bounded_delta_caps_depth_and_model_tiers_and_avoids_noop(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-bounded")
    manager = StrategyManager(
        repository=repository,
        min_samples=2,
        low_quality_threshold=0.5,
        ewma_alpha=0.5,
        cooldown_runs=0,
        max_retrieval_depth=4,
        executor_model_ladder=["executor-model", "executor-model-pro"],
        verification_level_ladder=["minimal", "standard"],
    )

    repository.create_strategy_version(
        StrategySnapshot(
            conversation_id=conversation_id,
            version=1,
            retrieval_depth=4,
            executor_model="executor-model-pro",
            critic_model="critic-model",
            verification_level="standard",
            rationale="Already at cap.",
            effective_at="2026-03-03T00:00:00Z",
        )
    )
    for index, score in enumerate([0.2, 0.19], start=1):
        repository.append_run_evaluation(
            conversation_id=conversation_id,
            run_id=f"cap-{index}",
            evaluation=CriticEvaluation(
                available=True,
                score=score,
                confidence=0.8,
                band=CriticBand.WEAK,
                rationale="weak sample",
                subscores={"overall": score},
            ),
        )

    result = manager.maybe_update_strategy(conversation_id=conversation_id)
    assert result.applied is False
    assert result.reason == "no_bounded_delta"
    assert repository.get_latest_strategy(conversation_id).version == 1


def test_feedback_signal_aggregates_source_unreliable_with_bounded_penalties(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-feedback-agg")
    manager = StrategyManager(repository=repository, feedback_window=10, max_source_penalty=0.6)

    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="run-1",
        feedback_type="source_unreliable",
        source_url="https://example.com/a",
    )
    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="run-2",
        feedback_type="source_unreliable",
        source_url="https://example.com/b",
    )
    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="run-3",
        feedback_type="answer_incorrect",
    )

    signal = manager.build_feedback_signal(conversation_id=conversation_id)

    assert isinstance(signal, FeedbackSignal)
    assert signal.strictness_shift == 1
    assert signal.source_penalties["domain:example.com"] > 0.0
    assert signal.source_penalties["domain:example.com"] <= 0.6
    assert signal.source_penalties["url:https://example.com/a"] <= 0.6


def test_feedback_decay_allows_recent_good_result_to_relax_signal(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-feedback-decay")
    manager = StrategyManager(repository=repository, feedback_window=10, feedback_decay=0.5)

    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="run-1",
        feedback_type="source_unreliable",
        source_url="https://old.example.com/a",
    )
    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="run-2",
        feedback_type="good_result",
    )
    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="run-3",
        feedback_type="good_result",
    )

    signal = manager.build_feedback_signal(conversation_id=conversation_id)

    assert signal.strictness_shift == -1
    assert signal.positive_count == 2
    assert signal.negative_count == 1


def test_feedback_safety_floor_preserved_under_positive_relaxation(tmp_path: Path) -> None:
    repository = _repo(tmp_path)
    conversation_id = repository.create_conversation("conv-feedback-floor")
    manager = StrategyManager(
        repository=repository,
        min_samples=2,
        low_quality_threshold=0.5,
        ewma_alpha=0.5,
        cooldown_runs=0,
        default_retrieval_depth=3,
        feedback_window=10,
    )
    repository.create_strategy_version(
        StrategySnapshot(
            conversation_id=conversation_id,
            version=1,
            retrieval_depth=4,
            executor_model="executor-model",
            critic_model="critic-model",
            verification_level="standard",
            rationale="Elevated from prior correction cycle.",
            effective_at="2026-03-03T00:00:00Z",
        )
    )
    for index, score in enumerate([0.92, 0.91], start=1):
        repository.append_run_evaluation(
            conversation_id=conversation_id,
            run_id=f"good-run-{index}",
            evaluation=CriticEvaluation(
                available=True,
                score=score,
                confidence=0.9,
                band=CriticBand.STRONG,
                rationale="Strong sample",
                subscores={"overall": score},
            ),
        )
    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="good-run-1",
        feedback_type="good_result",
    )
    repository.append_feedback(
        conversation_id=conversation_id,
        run_id="good-run-2",
        feedback_type="good_result",
    )

    result = manager.maybe_update_strategy(conversation_id=conversation_id)

    assert result.applied is True
    assert result.reason == "positive_feedback_relaxation"
    latest = repository.get_latest_strategy(conversation_id)
    assert latest is not None
    assert latest.retrieval_depth == 3
    assert latest.verification_level == "minimal"
