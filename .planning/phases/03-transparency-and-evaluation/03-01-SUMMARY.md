---
phase: 03-transparency-and-evaluation
plan: 01
subsystem: api
tags: [websocket, transparency, runtime, events]
requires:
  - phase: 02-knowledge-layer
    provides: websocket event channel and chat orchestration baseline
provides:
  - plan_ready websocket envelope with ordered step snapshot
  - plan_step_status websocket envelope with queued/running/completed/failed transitions
  - deterministic runtime-to-websocket emission order before execution starts
affects: [frontend-transparency-ui, websocket-protocol, run-progress-state]
tech-stack:
  added: []
  patterns: [ordered transparency event emission, step status callback from executor]
key-files:
  created: []
  modified:
    - backend/events/schema.py
    - backend/pipeline/runtime.py
    - backend/pipeline/executor.py
    - backend/chat/service.py
    - backend/tests/test_chat_ws.py
key-decisions:
  - "Emit plan_ready immediately after planning and before execute-stage running statuses."
  - "Generate plan_step_status running/completed/failed via executor callback to preserve execution order."
patterns-established:
  - "Runtime emits plan snapshot and queued statuses before step execution begins."
  - "ChatService remains protocol boundary that maps runtime events into websocket envelopes."
requirements-completed: [TRANS-01, TRANS-02, TRANS-03]
duration: 2 min
completed: 2026-03-03
---

# Phase 03 Plan 01: Transparency Event Contract Summary

**Backend now streams a deterministic pre-execution plan snapshot and per-step status transitions keyed by run_id for timeline rendering.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-03T01:39:58Z
- **Completed:** 2026-03-03T01:41:48Z
- **Tasks:** 1
- **Files modified:** 5

## Accomplishments
- Added typed websocket event contracts for `plan_ready` and `plan_step_status`.
- Ensured `plan_ready` emits once per run before any `running` status.
- Added websocket tests that validate payload shape and event ordering for transparency events.

## Task Commits

Each task was committed atomically:

1. **Task 1 (RED): Add failing websocket transparency tests** - `0d0d901` (test)
2. **Task 1 (GREEN): Implement transparency event contracts and ordering** - `f0b61fe` (feat)

## Files Created/Modified
- `backend/events/schema.py` - Added `plan_ready` and `plan_step_status` envelopes.
- `backend/pipeline/runtime.py` - Added plan snapshot and step-status runtime events with queued/running/completed/failed.
- `backend/pipeline/executor.py` - Added per-step status callback emissions during execution.
- `backend/chat/service.py` - Mapped runtime plan events to websocket protocol events.
- `backend/tests/test_chat_ws.py` - Added ordering/payload tests and stabilized lifecycle assertion.

## Decisions Made
- Emit `plan_ready` right after planning completes so UI receives the full ordered plan before any running step update.
- Keep backward compatibility by preserving existing lifecycle events (`step_started`, `step_completed`, `token`, `done`) while adding transparency-specific events.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Verification command environment lacked pytest**
- **Found during:** Task 1
- **Issue:** `pytest` is unavailable in PATH and cannot be installed in this environment due restricted package network access.
- **Fix:** Verified RED/GREEN behavior with `python3 -m unittest` targeted tests and full websocket test module.
- **Files modified:** None
- **Verification:** `python3 -m unittest backend.tests.test_chat_ws.ChatWebSocketTests.test_plan_ready_emits_before_step_running backend.tests.test_chat_ws.ChatWebSocketTests.test_plan_step_status_includes_required_fields_and_transitions`; `python3 -m unittest backend.tests.test_chat_ws`
- **Committed in:** `f0b61fe` (task implementation commit)

**2. [Rule 1 - Bug] Existing websocket test used brittle fixed index for lifecycle event**
- **Found during:** Task 1
- **Issue:** `events[-2] == "step_completed"` breaks when token count varies.
- **Fix:** Replaced fixed index assertion with lifecycle presence/order assertion.
- **Files modified:** `backend/tests/test_chat_ws.py`
- **Verification:** `python3 -m unittest backend.tests.test_chat_ws`
- **Committed in:** `f0b61fe` (task implementation commit)

---

**Total deviations:** 2 auto-fixed (Rule 1: 1, Rule 3: 1)  
**Impact on plan:** No scope creep; fixes were required to complete and verify this task in the current environment.

## Issues Encountered
Unable to run the exact plan verification command `pytest backend/tests/test_chat_ws.py -k "plan_ready or plan_step_status" -q` because `pytest` is unavailable and package install is blocked by network restrictions.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
Backend transparency contracts and ordering are in place for frontend timeline and active run status integration in subsequent plans.

## Self-Check: PASSED
- FOUND: `.planning/phases/03-transparency-and-evaluation/03-01-SUMMARY.md`
- FOUND: commit `0d0d901`
- FOUND: commit `f0b61fe`
