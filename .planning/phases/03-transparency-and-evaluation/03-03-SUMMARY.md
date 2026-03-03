---
phase: 03-transparency-and-evaluation
plan: 03
subsystem: api
tags: [evaluation, critic, model-policy, routing]
requires:
  - phase: 03-transparency-and-evaluation
    provides: transparency runtime/event baseline from 03-01
provides:
  - critic evaluation schema and evaluator with strict validation
  - dedicated critic model routing via pipeline model policy
  - non-fatal critic invocation in chat service after assistant generation
affects: [evaluation-pipeline, chat-runtime, model-routing]
tech-stack:
  added: []
  patterns: [schema-first evaluation contract, best-effort post-run critic stage]
key-files:
  created:
    - backend/evaluation/contracts.py
    - backend/evaluation/critic.py
    - backend/evaluation/__init__.py
  modified:
    - backend/llm/model_policy.py
    - backend/chat/service.py
    - backend/app/main.py
    - backend/tests/test_pipeline_routing.py
key-decisions:
  - "Critic routing uses a dedicated policy selector with executor-model fallback when critic_model is unset."
  - "ChatService executes critic evaluation as best-effort and swallows critic exceptions to preserve done lifecycle."
patterns-established:
  - "Critic outputs normalize to deterministic unavailable payload when invalid."
  - "Post-run evaluation is invoked after assistant text finalization and before terminal event emission."
requirements-completed: [EVOL-01]
duration: 18 min
completed: 2026-03-03
---

# Phase 03 Plan 03: Critic Scoring Core Summary

**Backend now includes a schema-validated critic evaluator with explicit critic model routing and non-fatal service integration.**

## Accomplishments
- Added `CriticEvaluation` contract and `CriticEvaluator` with strict payload validation.
- Extended `PipelineStageModelPolicy` with `critic_model`, `critic_fallbacks`, and `for_critic()`.
- Wired `CriticEvaluator` into app composition and `ChatService` as a non-blocking post-run capability.
- Added routing tests for critic contracts/model selection plus service tests proving critic failures do not block `done`.

## Verification
- `python3 - <<'PY' ...` targeted execution of critic/policy/non-fatal tests in `backend/tests/test_pipeline_routing.py` (pass).
- `python3 -m unittest backend.tests.test_chat_ws.ChatWebSocketTests.test_send_stream_emits_typed_lifecycle_events backend.tests.test_chat_ws.ChatWebSocketTests.test_plan_ready_emits_before_step_running -v` (pass).
- `python3 -m pytest backend/tests/test_pipeline_routing.py -k "critic or evaluation or policy or non-fatal" -q` could not run because `pytest` is unavailable in this environment.

## Self-Check: PASSED

