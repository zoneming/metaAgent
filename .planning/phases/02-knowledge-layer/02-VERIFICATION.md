---
phase: 02-knowledge-layer
verifier: gsd-verifier-fallback
verified_on: 2026-03-02
status: passed
goal: Build the knowledge layer with conversation-scoped ingestion, grounded citations, and hybrid web search evidence routing.
requirement_ids:
  - DOC-01
  - DOC-02
  - DOC-03
  - SRCH-01
  - SRCH-02
  - SRCH-03
---

# Phase 02 Verification - Knowledge Layer

## Verdict

Phase 02 goal achievement is verified with implementation and test evidence across upload, ingestion, citation grounding, and hybrid doc/web evidence routing.

## Required Artifact Review

Reviewed:
- `.planning/ROADMAP.md`
- `.planning/REQUIREMENTS.md`
- `.planning/STATE.md`
- `.planning/phases/02-knowledge-layer/02-01-PLAN.md`
- `.planning/phases/02-knowledge-layer/02-01-SUMMARY.md`
- `.planning/phases/02-knowledge-layer/02-02-PLAN.md`
- `.planning/phases/02-knowledge-layer/02-02-SUMMARY.md`
- `.planning/phases/02-knowledge-layer/02-03-PLAN.md`
- `.planning/phases/02-knowledge-layer/02-03-SUMMARY.md`
- `.planning/phases/02-knowledge-layer/02-04-PLAN.md`
- `.planning/phases/02-knowledge-layer/02-04-SUMMARY.md`

## Must-Have Outcome Verification

1. Conversation-scoped ingestion and detach-aware retrieval: verified.
- Document metadata is persisted per conversation and supports detach state (`backend/chat/repository.py:108`, `backend/chat/repository.py:136`, `backend/chat/repository.py:158`, `backend/db/init.sql:35`).
- Ingestion stores provenance-rich chunks with strict conversation/document scope (`backend/knowledge/ingest.py:38`, `backend/knowledge/ingest.py:61`, `backend/knowledge/store.py:33`, `backend/knowledge/store.py:73`).
- Retrieval helper excludes detached docs (`backend/knowledge/ingest.py:68`, `backend/knowledge/ingest.py:76`).

2. Grounded citations with clickable sources: verified.
- Backend formats deterministic inline `[n]` citations + `Sources` block (`backend/knowledge/citations.py:8`, `backend/knowledge/citations.py:51`).
- Chat service applies evidence resolver + citation formatter before token emission (`backend/chat/service.py:61`, `backend/chat/service.py:66`).
- Frontend renders markdown links as clickable anchors (`frontend/src/markdown/MessageMarkdown.tsx:12`, `frontend/src/markdown/MessageMarkdown.tsx:15`).

3. Hybrid web search evidence routing (document-first + conflict handling): verified.
- Planner injects `web.search` on recency/external intent and suppresses it for document-only prompts (`backend/pipeline/planner.py:48`, `backend/pipeline/planner.py:54`, `backend/pipeline/planner.py:57`).
- Web search adapter normalizes Tavily results and safe failures (`backend/knowledge/web_search.py:42`, `backend/knowledge/web_search.py:72`, `backend/knowledge/web_search.py:114`).
- Evidence resolver merges doc evidence first with bounded web evidence fallback (`backend/app/main.py:70`, `backend/app/main.py:97`).
- Hybrid formatter adds doc/web attribution and explicit conflict text before citations (`backend/app/main.py:108`, `backend/app/main.py:118`, `backend/app/main.py:123`).

## Requirement Evidence

- **DOC-01** (upload PDF via chat UI): passed
  - Attach button + PDF picker in composer (`frontend/src/chat/components/Composer.tsx:28`, `frontend/src/chat/components/Composer.tsx:39`).
  - Upload endpoint validates PDF and accepts `conversation_id` (`backend/api/uploads.py:40`, `backend/api/uploads.py:42`, `backend/api/uploads.py:49`).
  - Lifecycle UI shown with statuses and detach affordance (`frontend/src/chat/components/UploadStatus.tsx:11`, `frontend/src/chat/components/UploadStatus.tsx:48`).

- **DOC-02** (parse/chunk/embed for retrieval): passed
  - Ingestion pipeline parse/chunk/store (`backend/knowledge/ingest.py:52`, `backend/knowledge/ingest.py:54`, `backend/knowledge/ingest.py:61`).
  - Conversation-scoped storage contract (`backend/knowledge/store.py:17`, `backend/knowledge/store.py:60`).
  - Upload processing invokes ingestion and emits lifecycle events (`backend/api/uploads.py:73`, `backend/api/uploads.py:85`, `backend/events/schema.py:87`).

- **DOC-03** (grounded answers from uploaded docs): passed
  - Retrieval returns normalized doc evidence from active docs only (`backend/knowledge/retrieve.py:24`, `backend/knowledge/retrieve.py:37`, `backend/knowledge/retrieve.py:57`).
  - Chat response path grounds output via evidence + citations (`backend/chat/service.py:61`, `backend/chat/service.py:66`).
  - End-to-end document-only behavior verified (`backend/tests/test_end_to_end_chat.py:143`).

- **SRCH-01** (web search when current/external info needed): passed
  - Planner recency/external trigger policy (`backend/pipeline/planner.py:49`, `backend/pipeline/planner.py:65`, `backend/pipeline/planner.py:91`).
  - Permission-gated tool wiring + Tavily adapter (`backend/agents/registry.py:17`, `backend/tools/router.py:29`, `backend/knowledge/web_search.py:42`).
  - End-to-end recency trigger test (`backend/tests/test_end_to_end_chat.py:185`).

- **SRCH-02** (numbered inline citations): passed
  - Inline citation marker injection (`backend/knowledge/citations.py:36`, `backend/knowledge/citations.py:47`).
  - Citation formatting test coverage (`backend/tests/test_citations.py:58`, `backend/tests/test_citations.py:125`).

- **SRCH-03** (clickable citation source URLs): passed
  - Sources block renders markdown links with source URLs (`backend/knowledge/citations.py:60`, `backend/knowledge/citations.py:61`).
  - Frontend markdown renderer outputs clickable links (`frontend/src/markdown/MessageMarkdown.tsx:15`).
  - End-to-end mixed evidence includes source URL assertion (`backend/tests/test_end_to_end_chat.py:229`).

## Plan Frontmatter Cross-Reference

Plan requirement IDs found in frontmatter:
- `02-01-PLAN.md`: `DOC-02`
- `02-02-PLAN.md`: `DOC-01`, `DOC-02`
- `02-03-PLAN.md`: `DOC-03`, `SRCH-02`, `SRCH-03`
- `02-04-PLAN.md`: `DOC-03`, `SRCH-01`, `SRCH-02`, `SRCH-03`

All IDs exist in `.planning/REQUIREMENTS.md` and the union exactly covers Phase 02 requirement set:
`DOC-01`, `DOC-02`, `DOC-03`, `SRCH-01`, `SRCH-02`, `SRCH-03`.

## Verification Execution Evidence

Fresh commands executed:
- `python3 -m unittest backend.tests.test_end_to_end_chat` -> passed (7 tests).
- `npm --prefix frontend test -- chatSession.test.tsx --run` -> passed (9 tests).
- `npm --prefix frontend test -- markdown.test.tsx --run` -> passed (5 tests).
- `pytest ...` commands could not run because `pytest` is not installed in this environment.
- Equivalent direct Python execution of pytest-style backend tests (`test_knowledge_ingest`, `test_upload_api`, `test_citations`, `test_pipeline_routing`) -> passed (18/18 test functions).

## Residual Risks / Test Gaps

- Environment gap: backend canonical `pytest` runner is unavailable (`pytest: command not found`), so backend verification used equivalent direct function execution plus unittest suites.
- Minor runtime hygiene: `backend.tests.test_end_to_end_chat` emits sqlite connection `ResourceWarning`; this did not fail tests but indicates cleanup hardening opportunity.
