---
phase: 02-knowledge-layer
plan: 02
subsystem: api
tags: [fastapi, websocket, upload, react, vitest]
requires:
  - phase: 02-knowledge-layer
    provides: conversation-scoped ingestion and detach-aware retrieval foundation
provides:
  - pdf upload API with lifecycle status events and detach endpoint
  - websocket-compatible upload_status and document_detached event contracts
  - chat composer attach flow with per-document status and detach controls
affects: [grounded-qna, chat-ux, protocol-contracts]
tech-stack:
  added: [multipart upload route, upload lifecycle UI component]
  patterns: [conversation-scoped upload events, ready-state system feedback, explicit detach controls]
key-files:
  created:
    - backend/api/uploads.py
    - backend/tests/test_upload_api.py
    - frontend/src/chat/components/UploadStatus.tsx
  modified:
    - backend/app/main.py
    - backend/events/schema.py
    - backend/chat/session_manager.py
    - backend/api/ws_chat.py
    - frontend/src/chat/components/Composer.tsx
    - frontend/src/chat/ChatApp.tsx
    - frontend/src/chat/useChatSession.ts
    - frontend/src/chat/__tests__/chatSession.test.tsx
key-decisions:
  - "Upload lifecycle events are emitted on the shared chat websocket channel as typed server events."
  - "Ready uploads append a chat-visible assistant system-style message naming the document and grounding activation."
patterns-established:
  - "Upload API validates PDF type and normalizes failures to safe user-facing messages."
  - "Document detach state is reflected both by API response and websocket event reconciliation in session state."
requirements-completed: [DOC-01, DOC-02]
duration: 9min
completed: 2026-03-02
---

# Phase 02 Plan 02: Upload Lifecycle UX Summary

**Conversation-scoped PDF attach now streams Uploading -> Processing -> Ready states into chat UI, with explicit detach controls and safe failure handling.**

## Performance

- **Duration:** 9 min
- **Started:** 2026-03-02T09:41:23Z
- **Completed:** 2026-03-02T09:50:05Z
- **Tasks:** 3
- **Files modified:** 12

## Accomplishments
- Added `/api/uploads` and `/api/uploads/{document_id}/detach` endpoints with PDF validation, temporary-file processing, ingestion kickoff, and normalized failure responses.
- Extended websocket event contracts and session broadcast plumbing so upload lifecycle and detach events reach active chat sessions in real time.
- Implemented composer attach flow plus upload status panel and detach action, with frontend regressions covering lifecycle transitions and ready/failure states.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add upload API and lifecycle event emission**
   - `69bab47` (test)
   - `7f15c03` (feat)
2. **Task 2: Implement chat composer attach flow with status and detach controls**
   - `8de796e` (feat)
3. **Task 3: Add frontend upload lifecycle regressions**
   - `c5935a2` (test)

**Plan metadata:** Pending final docs commit

## Files Created/Modified
- `backend/api/uploads.py` - Upload and detach API endpoints with lifecycle event emission.
- `backend/events/schema.py` - Added typed upload status and document detached events.
- `backend/chat/session_manager.py` - Added websocket conversation subscriptions and broadcast helper.
- `backend/api/ws_chat.py` - Registered/moved/removed socket subscriptions as conversation scope changes.
- `backend/tests/test_upload_api.py` - Added upload + detach API regressions.
- `frontend/src/chat/useChatSession.ts` - Added upload state machine, attach/detach API integration, ready system message insertion.
- `frontend/src/chat/components/Composer.tsx` - Added attach button with hidden PDF input.
- `frontend/src/chat/components/UploadStatus.tsx` - Added per-document lifecycle UI with detach/re-upload affordances.
- `frontend/src/chat/ChatApp.tsx` - Wired upload status panel and attach/detach handlers.
- `frontend/src/chat/__tests__/chatSession.test.tsx` - Added deterministic lifecycle/detach regression tests.

## Decisions Made
- Reused the existing chat websocket channel for upload lifecycle events to avoid introducing a second realtime transport contract.
- Ensured upload failure payloads are always user-safe (`Upload failed. Please try again.`) and never expose raw backend errors.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Expanded local FastAPI test harness to support HTTP upload route testing**
- **Found during:** Task 1
- **Issue:** Project-local `fastapi` shim only supported websockets, so upload endpoint tests could not exercise POST routes.
- **Fix:** Added minimal HTTP routing/`post` decorators, `HTTPException` handling, `UploadFile` abstraction, and `TestClient.post` support for form/files/json and path params.
- **Files modified:** `fastapi/app.py`, `fastapi/testclient.py`, `fastapi/__init__.py`
- **Verification:** `backend/tests/test_upload_api.py` passes via local Python harness.
- **Committed in:** `7f15c03`

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Required for executing Task 1 test/verification in this repository environment; no scope creep beyond testability support.

## Issues Encountered
- `pytest` command is unavailable in this environment, and `python3 -m pytest` is unavailable because `pytest` is not installed. Verification used an equivalent direct Python harness for `backend/tests/test_upload_api.py` and the planned Vitest command for frontend tests.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Upload lifecycle contract and UI are in place for grounded document Q&A integration.
- Ready for Phase 02 Plan 03 retrieval/citation behavior to consume active-document state and lifecycle messaging.

---
*Phase: 02-knowledge-layer*
*Completed: 2026-03-02*

## Self-Check: PASSED
- Found summary file: `.planning/phases/02-knowledge-layer/02-02-SUMMARY.md`
- Found task commits: `69bab47`, `7f15c03`, `8de796e`, `c5935a2`
