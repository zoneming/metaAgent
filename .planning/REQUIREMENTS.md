# Requirements: MetaAgent

**Defined:** 2026-03-02
**Core Value:** The system must intelligently route tasks through the right agents and tools, then learn from the results to get better over time.

## v1 Requirements

### Chat Experience

- [x] **CHAT-01**: User sends a message and sees a streaming response rendered word-by-word
- [x] **CHAT-02**: Responses render with full markdown (headers, bold, lists, code blocks, tables)
- [x] **CHAT-03**: Conversation history persists across page refresh (local/session storage)
- [x] **CHAT-04**: User can ask follow-up questions that reference prior messages in the conversation
- [x] **CHAT-05**: User can copy any response to clipboard with one click
- [x] **CHAT-06**: User can start a new conversation that clears prior context
- [x] **CHAT-07**: User can stop a response mid-generation

### Document Handling

- [x] **DOC-01**: User can upload a PDF file through the chat UI
- [x] **DOC-02**: System parses, chunks, and embeds uploaded PDF for retrieval
- [x] **DOC-03**: User can ask questions about uploaded PDF and get accurate answers grounded in document content

### Search & Retrieval

- [x] **SRCH-01**: System searches the public web when the task requires current or external information
- [x] **SRCH-02**: Responses include numbered source citations inline
- [x] **SRCH-03**: Citations link to the original source URL (clickable)

### Core Agent Pipeline

- [x] **AGENT-01**: System classifies incoming tasks by type (research, summarize, analyze, etc.)
- [x] **AGENT-02**: LLM-based planner creates multi-step execution plans for each task
- [x] **AGENT-03**: Execution engine runs plan steps through appropriate agents (RAG, web search, worker)
- [x] **AGENT-04**: Permission-aware tool router gates all tool access — no tool directly accessible to LLM
- [x] **AGENT-05**: Multi-model support — different LLMs for different agents/tasks
- [x] **AGENT-06**: Sandboxed code execution via Docker (network-isolated, memory-limited, auto-destroyed)

### Agent Transparency

- [x] **TRANS-01**: Before executing, system displays the step-by-step plan to the user
- [x] **TRANS-02**: During execution, system shows live progress (which step is active, status updates)
- [x] **TRANS-03**: Each plan step shows which agent handles it ("Research Agent", "Critic Agent", etc.)

### Self-Evolution

- [x] **EVOL-01**: Critic agent evaluates output quality after each task and assigns a score
- [x] **EVOL-02**: Quality/confidence score is visible to the user per response
- [x] **EVOL-03**: Strategy manager adjusts policies (retrieval depth, model selection, verification steps) when scores trend low
- [x] **EVOL-04**: System shows "getting smarter" indicators to the user when strategies are updated
- [x] **EVOL-05**: User can provide corrections ("that source is unreliable") that influence future behavior

### Output & Export

- [x] **OUT-01**: System generates structured comparative analysis tables when appropriate
- [x] **OUT-02**: User can export a research conversation as a PDF report
- [x] **OUT-03**: System can execute calculations in sandbox and return results (user never sees code)

### Error Handling

- [x] **ERR-01**: System shows human-readable error messages when things fail (not stack traces)
- [x] **ERR-02**: Transient LLM API errors auto-retry with exponential backoff
- [x] **ERR-03**: System communicates rate limits or overload clearly to the user

## v2 Requirements

### Upload Polish

- **UPLOAD-01**: Multi-file upload (batch upload multiple documents at once)
- **UPLOAD-02**: Drag-and-drop upload
- **UPLOAD-03**: Upload progress indicator with processing status
- **UPLOAD-04**: DOCX and TXT file type support

### Mobile

- **MOBILE-01**: Chat UI responsive and usable on mobile viewports

### Response Enhancement

- **RESP-01**: Response regeneration ("Try again" button)

### Source Quality

- **SRCQ-01**: Source quality indicators (peer-reviewed vs blog post classification)

### Self-Evolution Depth

- **EVOLD-01**: Learning journal — user-accessible log of system improvements
- **EVOLD-02**: Before/after comparisons showing improvement on similar tasks

### Memory & Personalization

- **MEM-01**: Research preferences memory (prefers academic sources, executive summaries first, etc.)
- **MEM-02**: Topic expertise tracking (adapts depth to user's demonstrated knowledge level)
- **MEM-03**: Cross-session context (connects research threads across sessions)

### Output Richness

- **OUTR-01**: Data visualization — auto-generate charts from research data
- **OUTR-02**: Research brief generation — one-click structured research report
- **OUTR-03**: Data file analysis — upload CSV/Excel, ask questions, get analysis

## Out of Scope

| Feature | Reason |
|---------|--------|
| Connected service integrations (Google Drive, Notion, Confluence) | OAuth complexity, defer to v2+ |
| Pre-loaded knowledge base curation | Defer to v2+ |
| User accounts and authentication | No auth for v1, single-user/demo mode |
| Real-time collaboration | Research is inherently solo work |
| Voice input/output | Enormous complexity, wrong priority for v1 |
| Image generation | Irrelevant for research output |
| Prompt engineering UI | Non-technical users; hide behind task classifier |
| Agent builder / workflow editor | Consumer research tool, not a developer platform |
| Plugin/extension marketplace | Premature abstraction before core product works |
| Model selection dropdown | Non-technical users don't know models; auto-route via strategy manager |
| Chat personas / custom characters | Dilutes research-quality brand |
| Fine-tuning from user data | Privacy minefield; use RAG + strategy manager instead |
| Autonomous long-running tasks (>2 min) | Unreliable, impossible to debug, users lose trust |
| Social features (sharing, profiles) | Different product; export via PDF instead |
| Gamification (streaks, points, badges) | Signals toy product, repels professional users |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| CHAT-01 | Phase 1 | Complete |
| CHAT-02 | Phase 1 | Complete |
| CHAT-03 | Phase 1 | Complete |
| CHAT-04 | Phase 1 | Complete |
| CHAT-05 | Phase 1 | Complete |
| CHAT-06 | Phase 1 | Complete |
| CHAT-07 | Phase 1 | Complete |
| DOC-01 | Phase 2 | Complete |
| DOC-02 | Phase 2 | Complete |
| DOC-03 | Phase 2 | Complete |
| SRCH-01 | Phase 2 | Complete |
| SRCH-02 | Phase 2 | Complete |
| SRCH-03 | Phase 2 | Complete |
| AGENT-01 | Phase 1 | Complete |
| AGENT-02 | Phase 1 | Complete |
| AGENT-03 | Phase 1 | Complete |
| AGENT-04 | Phase 1 | Complete |
| AGENT-05 | Phase 1 | Complete |
| AGENT-06 | Phase 5 | Complete |
| TRANS-01 | Phase 3 | Complete |
| TRANS-02 | Phase 3 | Complete |
| TRANS-03 | Phase 3 | Complete |
| EVOL-01 | Phase 3 | Complete |
| EVOL-02 | Phase 3 | Complete |
| EVOL-03 | Phase 4 | Complete |
| EVOL-04 | Phase 4 | Complete |
| EVOL-05 | Phase 4 | Complete |
| OUT-01 | Phase 5 | Complete |
| OUT-02 | Phase 5 | Complete |
| OUT-03 | Phase 5 | Complete |
| ERR-01 | Phase 1 | Complete |
| ERR-02 | Phase 1 | Complete |
| ERR-03 | Phase 1 | Complete |

**Coverage:**
- v1 requirements: 33 total
- Mapped to phases: 33
- Unmapped: 0

---
*Requirements defined: 2026-03-02*
*Last updated: 2026-03-02 after roadmap creation*
