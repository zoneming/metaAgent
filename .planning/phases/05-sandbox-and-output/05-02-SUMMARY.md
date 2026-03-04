---
phase: 05-sandbox-and-output
plan: 02
subsystem: api
tags: [comparative-output, markdown-table, chat-post-processing, pydantic]
requires:
  - phase: 05-sandbox-and-output
    provides: sandbox-safe execution and output sanitization from Plan 01
provides:
  - Typed comparative table contracts for deterministic output shaping
  - Deterministic markdown table renderer with sparse-cell and escaping safety
  - Chat post-processing hook that inserts tables only for comparative prompts
affects: [chat-response-formatting, output-export-foundations, frontend-markdown-rendering]
tech-stack:
  added: [backend reports module]
  patterns: [typed output contracts, deterministic markdown rendering, intent-gated post-processing]
key-files:
  created:
    - backend/reports/__init__.py
    - backend/reports/contracts.py
    - backend/reports/tables.py
  modified:
    - backend/chat/service.py
    - backend/tests/test_output_tables.py
key-decisions:
  - "Comparative rendering uses a typed ComparativeTable model and fixed column order to guarantee stable markdown output."
  - "Comparative table insertion runs after citation formatting and only for comparison-intent prompts to avoid non-comparative regressions."
patterns-established:
  - "Output-table pattern: construct a typed table first, then render markdown with centralized escaping and sparse-value normalization."
  - "Chat post-processing pattern: apply optional output transformations in ChatService after grounding/citation enrichment."
requirements-completed: [OUT-01]
duration: 1m 38s
completed: 2026-03-04
---

# Phase 05 Plan 02: Comparative Output Tables Summary

**Comparative responses now produce deterministic markdown tables from typed contracts while keeping non-comparative and citation flows intact.**

## Performance

- **Duration:** 1m 38s
- **Started:** 2026-03-04T10:10:10+09:00
- **Completed:** 2026-03-04T10:11:48Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- Added a dedicated `backend.reports` package with typed table contracts and deterministic markdown rendering utilities.
- Added comparative intent parsing helpers and row materialization that tolerates sparse cells and escapes markdown-sensitive values.
- Integrated comparative table insertion into `ChatService` post-processing without affecting non-comparative outputs.
- Extended regression coverage for deterministic rendering, sparse handling, escaping, comparative trigger behavior, and non-comparative bypass behavior.

## Task Commits

Each task was committed atomically:

1. **Task 1: Create typed comparative table contracts and deterministic renderer**
2. `058da21` (test) RED: failing comparative renderer coverage
3. `ba2881c` (feat) GREEN: reports contracts + renderer implementation
4. **Task 2: Integrate comparative table formatting into chat output flow**
5. `6fc7987` (test) RED: failing comparative chat integration tests
6. `1a873f3` (feat) GREEN: ChatService comparative post-processing integration

## Files Created/Modified
- `backend/reports/contracts.py` - Typed comparative table contracts (`columns`, `rows`, `cells`) for deterministic rendering.
- `backend/reports/tables.py` - Table rendering, markdown escaping, sparse-cell normalization, and comparative-intent table append helper.
- `backend/reports/__init__.py` - Exports report contracts/helpers.
- `backend/chat/service.py` - Comparative output hook applied after citation composition.
- `backend/tests/test_output_tables.py` - Regression tests for renderer correctness and chat comparative integration behavior.

## Decisions Made
- Keep comparative table contract minimal and explicit (`ComparativeTable`, `ComparativeTableColumn`, `ComparativeTableRow`) to support reuse by export/report layers.
- Append comparative tables after citation formatting so existing source attribution remains untouched.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Corrected contradictory pipe-count assertion in output-table test**
- **Found during:** Task 1 (renderer GREEN verification)
- **Issue:** Test expected exactly 8 `|` characters per table row while its own expected markdown rows contained 4.
- **Fix:** Updated assertion to require 4 pipes per line, matching valid markdown table row shape.
- **Files modified:** `backend/tests/test_output_tables.py`
- **Verification:** Direct Python execution of `test_output_tables` functions passed.
- **Committed in:** `ba2881c`

---

**Total deviations:** 1 auto-fixed (Rule 1: 1)
**Impact on plan:** No scope creep; fix was required for valid regression verification.

## Issues Encountered
- Plan-specified verification command `pytest backend/tests/test_output_tables.py -q` could not run because `pytest` is unavailable in this environment and outbound package download is blocked.
- Fallback verification executed all `backend/tests/test_output_tables.py` test functions directly via Python imports and they passed.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- OUT-01 contract/rendering baseline is complete and can be reused by PDF export/report generation in follow-up plans.
- No blockers for proceeding to 05-03.

## Self-Check: PASSED

- FOUND: `.planning/phases/05-sandbox-and-output/05-02-SUMMARY.md`
- FOUND commit: `058da21`
- FOUND commit: `ba2881c`
- FOUND commit: `6fc7987`
- FOUND commit: `1a873f3`

---
*Phase: 05-sandbox-and-output*
*Completed: 2026-03-04*
