from pathlib import Path

from backend.chat.repository import ChatRepository
from backend.evaluation.contracts import CriticBand, CriticEvaluation
from backend.strategy.contracts import (
    StrategyFieldChange,
    StrategySnapshot,
    StrategyUpdateRecord,
)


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
