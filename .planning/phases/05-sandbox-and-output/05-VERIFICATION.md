status: human_needed
score: 89
phase: 05-sandbox-and-output
verified_at: 2026-03-04
verifier: codex

# Phase Goal Verification: 05-sandbox-and-output

## Goal Verdict

**Phase goal:** User can get sandboxed calculations and export research as structured output.

**Verdict:** Mostly achieved in implementation and targeted tests, with two human verification items still required before declaring full pass in a production-like environment:
1. Canonical backend `pytest` suite for phase 05 could not be executed in this environment (`pytest` module missing).
2. Real Docker runtime behavior (actual container isolation/cleanup on this host) is not validated by an integration test; current evidence is code-level hardening + fake-container unit tests.

## Requirement Traceability Cross-Check (Plans vs REQUIREMENTS)

Plan frontmatter requirement IDs:
- `05-01-PLAN.md`: `AGENT-06`, `OUT-03`
- `05-02-PLAN.md`: `OUT-01`
- `05-03-PLAN.md`: `OUT-02`

Traceability/status in `.planning/REQUIREMENTS.md`:
- `AGENT-06 | Phase 5 | Complete`
- `OUT-01 | Phase 5 | Complete`
- `OUT-02 | Phase 5 | Complete`
- `OUT-03 | Phase 5 | Complete`

Result: **consistent** (all plan requirement IDs are present in traceability, mapped to Phase 5, and marked Complete).

Evidence:
- `.planning/phases/05-sandbox-and-output/05-01-PLAN.md:17`
- `.planning/phases/05-sandbox-and-output/05-02-PLAN.md:14`
- `.planning/phases/05-sandbox-and-output/05-03-PLAN.md:19`
- `.planning/REQUIREMENTS.md:145`
- `.planning/REQUIREMENTS.md:154`
- `.planning/REQUIREMENTS.md:155`
- `.planning/REQUIREMENTS.md:156`

## Must-Have Assessment

### 05-01 (AGENT-06, OUT-03): Sandboxed calculations

1) **Truth:** Calculation steps execute in Docker sandbox with strict limits.
- **Evidence found:** Docker run enforces `network_mode="none"`, `mem_limit`, `pids_limit`, `read_only=True`, `cap_drop=["ALL"]`, `security_opt=["no-new-privileges"]`.
- **Code refs:** `backend/sandbox/executor.py:64`, `backend/sandbox/executor.py:68`, `backend/sandbox/executor.py:69`, `backend/sandbox/executor.py:70`, `backend/sandbox/executor.py:71`, `backend/sandbox/executor.py:72`, `backend/sandbox/executor.py:73`
- **Test refs:** `backend/tests/test_sandbox_executor.py:58`-`backend/tests/test_sandbox_executor.py:64` (asserts hardening args)
- **Assessment:** **met (code + unit-test evidence)**, pending real-Docker host verification.

2) **Truth:** Containers are cleaned up on success/timeout/failure.
- **Evidence found:** `finally` block force-removes container.
- **Code refs:** `backend/sandbox/executor.py:112`-`backend/sandbox/executor.py:116`
- **Test refs:** `backend/tests/test_sandbox_executor.py:56`, `backend/tests/test_sandbox_executor.py:81`, `backend/tests/test_sandbox_executor.py:99`
- **Assessment:** **met**.

3) **Truth:** User-visible output never exposes code/commands/traces.
- **Evidence found:** allow-list sanitizer keeps only `ok/result/error`; pipeline strips internal execution fields recursively.
- **Code refs:** `backend/sandbox/sanitizer.py:5`, `backend/sandbox/sanitizer.py:9`, `backend/pipeline/executor.py:123`, `backend/pipeline/executor.py:125`-`backend/pipeline/executor.py:132`
- **Test refs:** `backend/tests/test_sandbox_executor.py:53`-`backend/tests/test_sandbox_executor.py:55`, `backend/tests/test_pipeline_routing.py:275`-`backend/tests/test_pipeline_routing.py:310`
- **Assessment:** **met**.

4) **Tool path integration (`sandbox.exec`)**
- **Evidence found:** permission + handler registration, app wiring, assistant invocation path.
- **Code refs:** `backend/agents/registry.py:18`, `backend/agents/registry.py:23`, `backend/agents/registry.py:55`-`backend/agents/registry.py:63`, `backend/app/main.py:172`, `backend/app/main.py:176`-`backend/app/main.py:179`, `backend/app/main.py:48`-`backend/app/main.py:57`
- **Test refs:** `backend/tests/test_pipeline_routing.py:169`-`backend/tests/test_pipeline_routing.py:194`
- **Assessment:** **met**.

### 05-02 (OUT-01): Structured comparative output tables

1) **Truth:** Comparative prompts produce structured deterministic markdown tables.
- **Evidence found:** comparative intent detection + table append; deterministic renderer via typed contracts.
- **Code refs:** `backend/reports/contracts.py:16`, `backend/reports/tables.py:22`, `backend/reports/tables.py:42`, `backend/chat/service.py:102`
- **Test refs:** `backend/tests/test_output_tables.py:14`, `backend/tests/test_output_tables.py:123`
- **Assessment:** **met**.

2) **Truth:** Sparse/missing cells render valid markdown.
- **Evidence found:** normalization to em-dash and fixed header/row generation.
- **Code refs:** `backend/reports/tables.py:100`-`backend/reports/tables.py:106`
- **Test refs:** `backend/tests/test_output_tables.py:38`, `backend/tests/test_output_tables.py:61`
- **Assessment:** **met**.

### 05-03 (OUT-02): Conversation PDF export

1) **Truth:** User can export conversation as downloadable PDF.
- **Evidence found:** `POST /api/exports` returns `application/pdf` with attachment filename; frontend calls endpoint and triggers browser download.
- **Code refs:** `backend/api/exports.py:24`, `backend/api/exports.py:50`, `frontend/src/chat/useChatSession.ts:767`-`frontend/src/chat/useChatSession.ts:778`, `frontend/src/chat/components/Composer.tsx:38`
- **Test refs:** `backend/tests/test_export_api.py:63`-`backend/tests/test_export_api.py:68`, `frontend/src/chat/__tests__/chatSession.test.tsx:609`-`frontend/src/chat/__tests__/chatSession.test.tsx:661`
- **Assessment:** **met**.

2) **Truth:** PDF includes messages, citations, plan summary, evaluation summary in deterministic order.
- **Evidence found:** deterministic section construction in PDF renderer and test asserts section order/content.
- **Code refs:** `backend/reports/pdf.py:82`-`backend/reports/pdf.py:117`
- **Test refs:** `backend/tests/test_export_api.py:71`-`backend/tests/test_export_api.py:80`
- **Assessment:** **met**.

3) **Truth:** Export preserves ongoing chat/streaming state.
- **Evidence found:** `exportConversation` does not mutate session state; test asserts message history unchanged on success and failure.
- **Code refs:** `frontend/src/chat/useChatSession.ts:767`-`frontend/src/chat/useChatSession.ts:779`
- **Test refs:** `frontend/src/chat/__tests__/chatSession.test.tsx:650`-`frontend/src/chat/__tests__/chatSession.test.tsx:661`, `frontend/src/chat/__tests__/chatSession.test.tsx:674`-`frontend/src/chat/__tests__/chatSession.test.tsx:688`
- **Assessment:** **met**.

## Runtime Verification Executed In This Session

Executed:
- `npm --prefix frontend test -- --run chatSession.test.tsx` -> **pass** (1 file, 17 tests).
- `python3 --version` -> **Python 3.13.5**.
- `python3 -m pytest ...` for backend phase-05 targets -> **failed** (`No module named pytest`).
- Backend fallback direct function execution for phase-05 tests -> **pass**:
  - `sandbox_fallback_ok`
  - `pipeline_fallback_ok`
  - `tables_fallback_ok`
  - `export_fallback_ok`

Interpretation: backend behaviors are validated by direct invocation of test functions and code inspection, but full `pytest` execution remains unverified in this environment.

## Gaps / Human Verification Needed

1) **Canonical backend test runner unavailable**
- Gap: Required backend `pytest` commands for 05-01/02/03 could not run due missing `pytest` module.
- Human action: run these in an environment with pytest installed:
  - `pytest backend/tests/test_sandbox_executor.py -q`
  - `pytest backend/tests/test_pipeline_routing.py -k "sandbox or permissions" -q`
  - `pytest backend/tests/test_output_tables.py -q`
  - `pytest backend/tests/test_export_api.py -q`

2) **No host-level real Docker integration proof in this run**
- Gap: Sandbox hardening/cleanup is validated with fake-container tests and code review, but not with a live Docker daemon in this session.
- Human action: run an integration test (or manual check) with Docker available to confirm runtime enforcement and teardown on this host.

## Final Status

`status: human_needed`

Rationale: Phase 05 implementation aligns with the goal and must-haves, and targeted runtime evidence is strong; however, production-grade verification still needs canonical backend pytest execution and at least one real-Docker sandbox run in the target environment.
