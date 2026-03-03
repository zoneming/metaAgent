---
phase: 04-self-evolution-engine
plan: 01
subsystem: database
tags: [sqlite, pydantic, strategy-manager, ewma, adaptation]
requires:
  - phase: 03-transparency-and-evaluation
    provides: run evaluation persistence and critic scoring events
provides:
  - versioned strategy snapshots and durable update history
  - bounded adaptation manager with trend gate and cooldown controls
  - chat-service observe hook for post-evaluation strategy adaptation
affects: [phase-04-plan-02, runtime-policy, websocket-strategy-events]
tech-stack:
  added: []
  patterns: [append-only strategy versioning, ewma-trend-gate, rowid-based cooldown]
key-files:
  created:
    - backend/strategy/contracts.py
    - backend/strategy/manager.py
    - backend/tests/test_strategy_manager.py
  modified:
    - backend/db/init.sql
    - backend/chat/repository.py
    - backend/chat/service.py
key-decisions:
  - "Adapt only after min-sample EWMA breaches threshold and cooldown run count is satisfied."
  - "Track cooldown via persisted latest quality rowid to keep adaptation deterministic."
patterns-established:
  - "Strategy updates are append-only and auditable through strategy_versions + strategy_updates."
  - "No-op bounded adaptation exits without creating new strategy versions."
requirements-completed: [EVOL-03]
duration: 8m
completed: 2026-03-03
---

# Phase 4 Plan 01: Self-Evolution Foundation Summary

**Bounded self-evolution foundation with append-only strategy versioning and EWMA/cooldown-gated adaptation logic.**

## Performance

- **Duration:** 8m
- **Started:** 2026-03-03T05:18:08Z
- **Completed:** 2026-03-03T05:26:20Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- Added SQLite strategy persistence schema for immutable versions and auditable updates.
- Introduced typed strategy contracts and repository APIs for latest strategy, versions, updates, and trend windows.
- Implemented `StrategyManager` with minimum samples, EWMA thresholding, cooldown enforcement, bounded deltas, and no-op prevention.
- Hooked `ChatService` post-evaluation flow into strategy observation for runtime adaptation orchestration.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add strategy persistence contracts and repository storage**
2. `c5da7f7` (`test`) - RED tests for strategy persistence/versioning
3. `c3912d7` (`feat`) - persistence schema/contracts/repository implementation
4. **Task 2: Implement trend-gated bounded adaptation manager**
5. `74f61b9` (`test`) - RED tests for trend gate/cooldown/bounded deltas
6. `9868283` (`feat`) - manager implementation and service integration

## Files Created/Modified
- `backend/db/init.sql` - Added `strategy_versions` and `strategy_updates` tables with indexes.
- `backend/strategy/contracts.py` - Added strategy snapshot/delta/update/result contracts.
- `backend/strategy/manager.py` - Added adaptation decision loop with guardrails and bounded transitions.
- `backend/chat/repository.py` - Added strategy persistence/read APIs and trend-window helpers.
- `backend/chat/service.py` - Added post-evaluation observe hook into strategy manager.
- `backend/tests/test_strategy_manager.py` - Added regression tests for persistence/versioning and adaptation guards.

## Decisions Made
- Used EWMA over the most recent quality window and enforced adaptation only when trend remains below threshold.
- Enforced cooldown by persisting latest evaluated rowid at update time and requiring a minimum number of new runs before next adaptation.
- Bounded adaptation to one-step deltas (retrieval depth, executor tier, verification level) and skipped version creation for no-op candidates.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Resolved circular import between strategy package and repository**
- **Found during:** Task 2
- **Issue:** `backend.strategy.__init__` re-exported `StrategyManager`, causing circular import when repository imported strategy contracts.
- **Fix:** Removed `StrategyManager` re-export from package `__init__` and imported manager directly where needed.
- **Files modified:** `backend/strategy/__init__.py`
- **Verification:** `python3 -c "import backend.tests.test_strategy_manager"` succeeded.
- **Committed in:** `9868283`

**2. [Rule 3 - Blocking] Pytest unavailable in offline execution environment**
- **Found during:** Task 1 and final verification
- **Issue:** `pytest` command and `python3 -m pytest` were unavailable, and network-restricted environment prevented dependency install.
- **Fix:** Executed manual Python harness calling all strategy tests directly as functional verification fallback.
- **Files modified:** None
- **Verification:** `manual-tests-ok`
- **Committed in:** N/A (environmental)

---

**Total deviations:** 2 auto-fixed (1 bug, 1 blocking)
**Impact on plan:** Core behavior and contracts were fully implemented; verification used an offline fallback due environment constraints.

## Issues Encountered
- The environment lacks `pytest`; direct pytest execution could not be performed.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Strategy persistence and adaptation contracts are stable for downstream event/UI integration in later Phase 4 plans.
- Remaining risk: CI or local environment with pytest should run the authored tests using the plan’s exact command.

## Self-Check: PASSED
