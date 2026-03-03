---
phase: 05-sandbox-and-output
plan: 01
subsystem: infra
tags: [docker, sandbox, tool-router, security, output-sanitization]
requires:
  - phase: 01-foundation-and-chat-pipeline
    provides: tool router contracts and role-based permissions
provides:
  - Hardened Docker-backed sandbox execution path via `sandbox.exec`
  - Sanitized execution envelopes that hide code, commands, and traces
  - Pipeline output guard that strips internal execution fields
affects: [pipeline-execution, tool-routing, assistant-output]
tech-stack:
  added: [Docker SDK integration point (lazy import), sandbox contracts]
  patterns: [deny-by-default tool permissions, allow-list output sanitization]
key-files:
  created:
    - backend/sandbox/__init__.py
    - backend/sandbox/contracts.py
    - backend/sandbox/executor.py
    - backend/sandbox/sanitizer.py
    - backend/tests/test_sandbox_executor.py
  modified:
    - backend/agents/registry.py
    - backend/app/main.py
    - backend/pipeline/executor.py
    - backend/tests/test_pipeline_routing.py
key-decisions:
  - "Sandbox requests are constrained to arithmetic expressions and always execute with network disabled and strict container hardening."
  - "Assistant-visible payloads are protected at two layers: sandbox payload sanitizer plus pipeline-level internal-field stripping."
patterns-established:
  - "Sandbox tool integration: register permission + handler in registry and invoke via StepToolInvoker."
  - "Output safety pattern: remove internal execution fields recursively before step results are persisted/rendered."
requirements-completed: [AGENT-06, OUT-03]
duration: 4m 46s
completed: 2026-03-03
---

# Phase 05 Plan 01: Hardened Sandbox Tool Path Summary

**Docker-isolated arithmetic execution now runs through `sandbox.exec` with strict hardening and sanitized user-safe output envelopes.**

## Performance

- **Duration:** 4m 46s
- **Started:** 2026-03-03T11:13:16Z
- **Completed:** 2026-03-03T11:18:02Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments
- Added a new sandbox subsystem with typed contracts, sanitizer, and Docker-backed executor using fixed security defaults.
- Integrated `sandbox.exec` into role permissions and tool handlers, then wired it into app bootstrap and assistant tool flow.
- Added regression coverage for sandbox hardening/cleanup and routing/leakage protections, and added pipeline-level response scrubbing.

## Task Commits

Each task was committed atomically:

1. **Task 1: Build hardened sandbox runtime contracts and executor**
2. `62fc0e2` (test) RED: failing sandbox executor tests
3. `97472a1` (feat) GREEN: sandbox contracts, executor, sanitizer
4. **Task 2: Integrate sandbox tool into agent pipeline with permission gating**
5. `0b01a2e` (test) RED: failing sandbox routing tests
6. `4e48d90` (feat) GREEN: registry/app/pipeline integration and output guards

## Files Created/Modified
- `backend/sandbox/contracts.py` - Request/response contracts for sandbox execution envelopes.
- `backend/sandbox/executor.py` - Hardened Docker runtime wrapper with timeout/error normalization and deterministic cleanup.
- `backend/sandbox/sanitizer.py` - Allow-list sanitizer for assistant-visible execution payload fields.
- `backend/agents/registry.py` - `sandbox.exec` permission and handler registration.
- `backend/pipeline/executor.py` - Recursive stripping of internal execution fields from step outputs.
- `backend/app/main.py` - App wiring for sandbox executor and assistant tool invocation path.
- `backend/tests/test_sandbox_executor.py` - Sandbox runtime behavior and cleanup tests.
- `backend/tests/test_pipeline_routing.py` - Sandbox permission/routing and leakage-prevention tests.

## Decisions Made
- Use a fixed, hardened Docker profile (`network_mode=none`, `read_only=True`, `cap_drop=ALL`, `no-new-privileges`, bounded memory/pids, timeout) for all sandbox executions.
- Enforce defense-in-depth output safety: sanitize tool handler payloads and also strip forbidden execution internals in pipeline executor.

## Deviations from Plan

None - implementation scope and file targets matched the plan.

## Issues Encountered
- The environment does not provide `pytest` and outbound package install is blocked, so plan-specified pytest commands could not be executed.
- Equivalent direct Python checks were run by importing and executing the new test functions for sandbox and pipeline assertions.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Sandbox execution and leak-safe routing are in place for phase follow-up plans.
- Remaining work can build on `sandbox.exec` without changing the tool-router contract.

## Self-Check: PASSED

- FOUND: `.planning/phases/05-sandbox-and-output/05-01-SUMMARY.md`
- FOUND commit: `62fc0e2`
- FOUND commit: `97472a1`
- FOUND commit: `0b01a2e`
- FOUND commit: `4e48d90`

---
*Phase: 05-sandbox-and-output*
*Completed: 2026-03-03*
