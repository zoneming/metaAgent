# Roadmap: MetaAgent

## Overview

MetaAgent delivers a self-evolving AI research assistant in six phases, ordered by strict dependency chains: a working chat pipeline first, then the knowledge layer (RAG + web search) that makes it a research tool, then transparency and evaluation infrastructure that lets users see and measure quality, then the self-evolution engine that makes the system get smarter over time, and finally power features (sandboxed execution, export, structured output) that round out the product. The core value -- adaptive intelligence that improves with use -- is delivered in Phase 5, but a shippable research assistant exists after Phase 2.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation and Chat Pipeline** - End-to-end chat with classify-plan-execute agent pipeline
- [x] **Phase 2: Knowledge Layer** - Document upload, RAG retrieval, and web search with citations
- [x] **Phase 3: Transparency and Evaluation** - Agent visibility HUD and critic-based quality scoring
- [x] **Phase 4: Self-Evolution Engine** - Strategy adaptation, user feedback loop, and improvement indicators
- [x] **Phase 5: Sandbox and Output** - Sandboxed code execution, structured output, and PDF export
- [ ] **Phase 6: Polish and Hardening** - Edge cases, performance, and production readiness

## Phase Details

### Phase 1: Foundation and Chat Pipeline
**Goal**: User can have a streaming conversation with an AI research assistant that classifies tasks, creates plans, executes through agents, and handles errors gracefully
**Depends on**: Nothing (first phase)
**Requirements**: CHAT-01, CHAT-02, CHAT-03, CHAT-04, CHAT-05, CHAT-06, CHAT-07, AGENT-01, AGENT-02, AGENT-03, AGENT-04, AGENT-05, ERR-01, ERR-02, ERR-03
**Success Criteria** (what must be TRUE):
  1. User sends a message and sees the response stream in word-by-word with full markdown rendering (headers, bold, lists, code blocks, tables)
  2. User can start a new conversation, ask follow-up questions that reference prior context, and reload the page without losing history
  3. User can copy any response to clipboard and stop a response mid-generation
  4. System classifies the task, generates a multi-step plan, and executes it through the correct agent using the appropriate LLM model -- all gated through permission-aware tool routing
  5. When something fails, user sees a human-readable error message (not a stack trace), transient LLM errors auto-retry, and rate limits are communicated clearly
**Plans**: 6 plans

Plans:
- [x] 01-01: Backend infrastructure (FastAPI, WebSocket, event bus, LLM abstraction via LiteLLM, SQLite)
- [x] 01-02: Core agent pipeline (task classifier, planner, execution engine, tool router, multi-model routing)
- [x] 01-03: Chat UI (React frontend with streaming, markdown, history, copy, stop, new conversation, error display)
- [x] 01-04: Integration and error handling (end-to-end pipeline wiring, retry logic, rate limit handling, error formatting)
- [x] 01-05: Frontend markdown and error UX polish
- [x] 01-06: Frontend/backend websocket contract alignment and live integration verification

### Phase 2: Knowledge Layer
**Goal**: User can upload documents and search the web to get cited, grounded research answers
**Depends on**: Phase 1
**Requirements**: DOC-01, DOC-02, DOC-03, SRCH-01, SRCH-02, SRCH-03
**Success Criteria** (what must be TRUE):
  1. User uploads a PDF through the chat UI and asks questions about it, receiving answers grounded in the document content (not hallucinated)
  2. System searches the public web when a question requires current or external information
  3. Responses include numbered source citations inline, and each citation links to the original source URL (clickable)
**Plans**: 4 plans

Plans:
- [x] 02-01-PLAN.md: Conversation-scoped document ingestion foundation (metadata schema, parse/chunk/store, detach-aware retrieval primitives)
- [x] 02-02-PLAN.md: Upload lifecycle UX (attach button, Uploading->Processing->Ready status, retry failures, explicit detach controls)
- [x] 02-03-PLAN.md: Citation-first grounded answers (inline numbered citations, Sources block, clickable citation links in markdown renderer)
- [x] 02-04-PLAN.md: Web search and hybrid evidence policy (auto-trigger for recency/external intent, document-first retrieval, conflict-aware citations)

### Phase 3: Transparency and Evaluation
**Goal**: User can see what the system is doing at every step and how well it performed
**Depends on**: Phase 2
**Requirements**: TRANS-01, TRANS-02, TRANS-03, EVOL-01, EVOL-02
**Success Criteria** (what must be TRUE):
  1. Before executing, the system displays the step-by-step plan to the user with each step showing which agent handles it
  2. During execution, the system shows live progress indicating which step is active and its status
  3. After task completion, a critic agent evaluates the output and the quality/confidence score is visible to the user
**Plans**: 5 plans

Plans:
- [x] 03-01-PLAN.md: Transparency backend contracts + ordered emissions (plan snapshot and step-status events)
- [x] 03-02-PLAN.md: Transparency frontend timeline/progress UI (run-scoped reducers and agent labels)
- [x] 03-03-PLAN.md: Critic scoring core (contracts, evaluator, non-fatal service integration)
- [x] 03-04-PLAN.md: Evaluation persistence + websocket publication (durable run records and completion events)
- [x] 03-05-PLAN.md: Frontend score visibility wiring (evaluation state mapping and score badges)

### Phase 4: Self-Evolution Engine
**Goal**: System visibly gets smarter over time by adapting strategies based on evaluation scores and user feedback
**Depends on**: Phase 3
**Requirements**: EVOL-03, EVOL-04, EVOL-05
**Success Criteria** (what must be TRUE):
  1. When quality scores trend low, the strategy manager adjusts policies (retrieval depth, model selection, verification steps) automatically
  2. User sees "getting smarter" indicators when strategies are updated, making the system's improvement visible
  3. User can provide corrections (e.g., "that source is unreliable") that influence future behavior
**Plans**: 5 plans

Plans:
- [x] 04-01-PLAN.md: Strategy foundation (persistence/contracts/manager with bounded trend-gated adaptation)
- [x] 04-02-PLAN.md: Feedback ingestion foundation (API router, validation, durable feedback storage)
- [x] 04-03-PLAN.md: Frontend feedback controls and improvement indicators (in-chat corrections + strategy update UX)
- [x] 04-04-PLAN.md: Runtime strategy application and strategy_updated event wiring
- [x] 04-05-PLAN.md: Feedback-driven policy influence wiring (planner/retrieval bounded behavior changes)

### Phase 5: Sandbox and Output
**Goal**: User can get sandboxed calculations and export research as structured output
**Depends on**: Phase 1 (can run in parallel with Phases 3-4 after Phase 2)
**Requirements**: AGENT-06, OUT-01, OUT-02, OUT-03
**Success Criteria** (what must be TRUE):
  1. System executes code in a Docker sandbox (network-isolated, memory-limited, auto-destroyed) and returns results without the user ever seeing code
  2. System generates structured comparative analysis tables when appropriate for the research question
  3. User can export a research conversation as a PDF report
**Plans**: 3 plans

Plans:
- [x] 05-01-PLAN.md: Sandboxed execution (Docker SDK integration, hardened container config, code agent, result extraction)
- [x] 05-02-PLAN.md: Deterministic comparative table output contracts and chat integration
- [x] 05-03-PLAN.md: Conversation-to-PDF export and report artifact delivery

### Phase 6: Polish and Hardening
**Goal**: System is production-ready with edge cases handled, performance optimized, and security hardened
**Depends on**: Phases 4, 5
**Requirements**: (cross-cutting quality across all delivered requirements)
**Success Criteria** (what must be TRUE):
  1. All 33 v1 requirements verified end-to-end in a realistic usage scenario
  2. No unhandled error states -- every failure path produces a clear user-facing message
  3. Response latency stays under acceptable thresholds for streaming (first token < 2s), document upload (processing feedback within 3s), and web search (results within 10s)
  4. Docker sandbox cannot be escaped -- resource limits enforced, network isolated, containers auto-destroyed
**Plans**: TBD

Plans:
- [ ] 06-01: End-to-end verification and edge case fixes
- [ ] 06-02: Performance optimization and security hardening

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4 -> 5 -> 6
Note: Phase 5 (Sandbox and Output) can begin after Phase 2 if parallelizing with Phases 3-4.

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation and Chat Pipeline | 6/6 | Complete | 2026-03-02 |
| 2. Knowledge Layer | 4/4 | Complete | 2026-03-02 |
| 3. Transparency and Evaluation | 5/5 | Complete | 2026-03-03 |
| 4. Self-Evolution Engine | 5/5 | Complete | 2026-03-03 |
| 5. Sandbox and Output | 3/3 | Complete | 2026-03-04 |
| 6. Polish and Hardening | 0/2 | Not started | - |
