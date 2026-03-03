---
phase: 03-transparency-and-evaluation
plan: 05
subsystem: ui
tags: [react, websocket, evaluation, score-badge]
requires:
  - phase: 03-transparency-and-evaluation
    provides: evaluation_completed backend event contract and persistence from 03-04
provides:
  - run-scoped frontend evaluation state keyed by run_id
  - assistant message score/confidence badge rendering
  - graceful unavailable badge for non-scored runs
affects: [chat-ui, websocket-protocol, evaluation-visibility]
tech-stack:
  added: []
  patterns: [run-id-bound evaluation mapping, per-message badge projection]
key-files:
  created:
    - frontend/src/chat/components/ScoreBadge.tsx
  modified:
    - frontend/src/protocol/wsClient.ts
    - frontend/src/chat/useChatSession.ts
    - frontend/src/chat/components/MessageBubble.tsx
    - frontend/src/chat/ChatApp.tsx
    - frontend/src/chat/__tests__/chatSession.test.tsx
    - frontend/src/chat/__tests__/chatTransparencyUi.test.tsx
key-decisions:
  - "Store evaluation state keyed by run_id and map it to assistant messages via message.runId."
  - "Unavailable evaluations render explicit fallback text instead of hiding score surface."
patterns-established:
  - "Frontend protocol now includes typed `evaluation_completed` events."
  - "Message bubble composition supports optional run-bound evaluation metadata."
requirements-completed: [EVOL-02]
duration: 10 min
completed: 2026-03-03
---

# Phase 03 Plan 05: Frontend Score Visibility Summary

**Chat UI now shows quality/confidence badges on assistant responses when evaluation arrives, with a safe unavailable fallback.**

## Accomplishments
- Added typed `evaluation_completed` transport event in frontend websocket protocol.
- Added run-scoped `evaluationByRunId` reducer state in `useChatSession`.
- Added reusable `ScoreBadge` component and wired it into `MessageBubble`.
- Bound evaluations to assistant messages using `runId` projection in `ChatApp`.
- Added reducer and UI tests for scored and unavailable evaluation outcomes.

## Verification
- `npm --prefix frontend test -- --run -t "evaluation completed|run-scoped score|score badge|message bubble evaluation|plan status|agent label|plan timeline|run progress"` (pass).

## Self-Check: PASSED

