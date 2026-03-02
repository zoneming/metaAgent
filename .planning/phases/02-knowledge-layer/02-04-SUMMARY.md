---
phase: 02-knowledge-layer
plan: 04
subsystem: api
tags: [search, retrieval, citations, websocket]
requires:
  - phase: 02-knowledge-layer
    provides: citation-ready document evidence contracts and Sources rendering
provides:
  - Tavily-backed `web.search` adapter with normalized evidence payloads and safe failures
  - planner/executor hybrid policies for recency-triggered search, document-first behavior, and conflict text
  - end-to-end chat regression coverage for search triggers and mixed doc/web citations
affects: [grounded-answering, tool-routing, chat-runtime]
tech-stack:
  added: [tavily HTTP adapter]
  patterns: [document-first retrieval with external fallback, explicit hybrid source attribution]
key-files:
  created:
    - backend/knowledge/web_search.py
  modified:
    - backend/agents/registry.py
    - backend/tools/router.py
    - backend/pipeline/planner.py
    - backend/pipeline/executor.py
    - backend/app/main.py
    - backend/tests/test_pipeline_routing.py
    - backend/tests/test_end_to_end_chat.py
key-decisions:
  - "Planner applies deterministic recency/external trigger heuristics, but suppresses web search for document-only prompts."
  - "Hybrid answer formatting adds explicit doc/web attribution and conflict text before citation rendering."
patterns-established:
  - "Tool permissions remain deny-by-default and web.search is granted only to explicit roles."
  - "Chat evidence resolver merges document evidence first, then bounded web evidence."
requirements-completed: [DOC-03, SRCH-01, SRCH-02, SRCH-03]
duration: 7m
completed: 2026-03-02
---

# Phase 02 Plan 04: Knowledge Layer Web Search Summary

**Web-triggered hybrid retrieval now combines document-first evidence with permission-gated Tavily search and explicit conflict-attributed citations.**

## Performance

- **Duration:** 7m
- **Started:** 2026-03-02T09:54:40Z
- **Completed:** 2026-03-02T10:01:45Z
- **Tasks:** 3
- **Files modified:** 9

## Accomplishments
- Added a Tavily adapter (`web.search`) that returns normalized `{title,url,snippet,source_type}` items, bounds result count, and normalizes failures.
- Implemented planner/executor hybrid policies for recency/external triggers, document-only suppression, and explicit doc-vs-web conflict messaging.
- Added end-to-end chat tests proving doc-only behavior, recency-triggered web search, and mixed-evidence citation/attribution guarantees.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add Tavily-backed web search adapter and normalized result contract**
   - `5985638` (test)
   - `a469e0b` (feat)
2. **Task 2: Implement document-first + web-trigger planning and hybrid conflict response behavior**
   - `221147a` (test)
   - `d7aee7b` (feat)
3. **Task 3: Add end-to-end chat tests for search trigger and hybrid citations**
   - `f4d3a81` (test)

**Plan metadata:** Pending final docs commit

## Files Created/Modified
- `backend/knowledge/web_search.py` - Tavily API adapter with deterministic normalization and safe error envelopes.
- `backend/agents/registry.py` - Default tool handlers/permissions and explicit assistant+research `web.search` permissions.
- `backend/tools/router.py` - Added `is_permitted` helper for explicit permission checks and audit consistency.
- `backend/pipeline/planner.py` - Added recency/external trigger heuristics and document-only suppression policy.
- `backend/pipeline/executor.py` - Added conflict-aware hybrid output synthesis for mixed doc/web evidence.
- `backend/app/main.py` - Wired web search tool handler, permission map, hybrid evidence resolver, and hybrid citation formatter.
- `backend/tests/test_pipeline_routing.py` - Added RED/GREEN tests for Tavily contract and planner/executor policy behavior.
- `backend/tests/test_end_to_end_chat.py` - Added integration tests for doc-only routing, recency web triggers, and mixed citations.

## Decisions Made
- Applied deterministic trigger heuristics in planner to keep runtime behavior stable even with variable LLM planner output.
- Kept citation numbering/server-side source mapping centralized via existing citation formatter, while injecting explicit source attribution before formatting.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Assistant role lacked explicit web.search permission**
- **Found during:** Task 3 (end-to-end verification)
- **Issue:** Planner-added `web.search` hints on assistant steps triggered permission-denied runtime failures.
- **Fix:** Added explicit `assistant -> web.search` permission in default registry permissions.
- **Files modified:** `backend/agents/registry.py`
- **Verification:** `python3 -m unittest backend.tests.test_end_to_end_chat` passes after change.
- **Committed in:** `97c5565`

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Fix was required for correctness of planner-triggered web search; no scope expansion.

## Issues Encountered
- `pytest` is not installed in this environment (`command not found`), so plan verifications were executed via equivalent local Python test harness commands.

## User Setup Required

External service requires manual configuration:
- Set `TAVILY_API_KEY` from the Tavily dashboard to enable live public web search responses.

## Next Phase Readiness
- Phase 2 search trigger and hybrid evidence policies are implemented and covered by routing + end-to-end tests.
- Ready to transition to Phase 3 with grounded mixed-source responses and conflict surfacing in place.

---
*Phase: 02-knowledge-layer*
*Completed: 2026-03-02*

## Self-Check: PASSED
- Found summary file: `.planning/phases/02-knowledge-layer/02-04-SUMMARY.md`
- Found task commits: `5985638`, `a469e0b`, `221147a`, `d7aee7b`, `97c5565`, `f4d3a81`
