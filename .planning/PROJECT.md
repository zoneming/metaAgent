# MetaAgent

## What This Is

A self-evolving AI research assistant shipped as a product. Non-technical users interact through a chat UI to get knowledge work done — "Research X for me" — and the system orchestrates multiple specialized agents, retrieves from uploaded documents and the web, executes code in sandboxed environments, evaluates its own output quality, and adapts its strategies over time. Gets smarter per-user and globally with every task.

## Core Value

The system must intelligently route tasks through the right agents and tools, then learn from the results to get better over time. If the adaptive intelligence loop doesn't work, nothing else matters.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] User can chat with the system through a web UI
- [ ] System classifies incoming tasks by type (research, summarize, analyze, etc.)
- [ ] LLM-based planner creates multi-step execution plans per task
- [ ] RAG retrieval from user-uploaded documents (PDF, docs)
- [ ] Web search retrieval for public information
- [ ] Permission-aware tool routing — no tool directly accessible to LLM
- [ ] Sandboxed code execution via Docker (network-isolated, auto-destroyed)
- [ ] Multi-model support — different LLMs for different agents/tasks
- [ ] Critic/evaluator assesses output quality after each task
- [ ] Benchmark scorer tracks performance metrics
- [ ] Per-user memory — remembers preferences and past task context
- [ ] Global strategy adaptation — adjusts retrieval depth, model selection, verification steps based on aggregate performance
- [ ] Strategy manager updates policies when evaluation scores drop below threshold

### Out of Scope

- Connected service integrations (Google Drive, Notion, Confluence) — OAuth complexity, defer to v2
- Pre-loaded knowledge base curation — defer to v2
- User accounts and authentication — no auth for v1, single-user/demo mode
- Real-time collaboration — not needed for solo knowledge work
- Mobile app — web-first
- Video/audio processing — text and document focus for v1

## Context

- Design doc exists (`dev-doc.md`) with detailed architecture: meta controller → task classifier → planner → execution graph (RAG, worker, tool router, sandbox) → critic → benchmark scorer → strategy updater → memory store
- Architecture follows strict separation of concerns: LLM never accesses DB directly, all tools gated through permission-aware router, code execution sandboxed in Docker
- Multi-agent design includes specialized agents: worker agent, RAG agent, critic agent, with potential for multi-agent debate (research, coding, critic, verifier)
- Self-evolution mechanism: strategy manager adjusts retrieval depth, model temperature, model selection, and verification steps based on evaluation scores
- Deployment target: SaaS primary with self-hosted option for enterprise

## Constraints

- **Tech stack**: Python backend (FastAPI) + React frontend — established in design doc, team preference
- **Security**: No direct DB access from LLM, sandboxed execution with `--network none`, permission-aware tool routing — non-negotiable architectural constraints
- **LLM access**: Multi-model via API (OpenAI, Anthropic, open-source) — no single-vendor lock-in
- **Sandbox**: Docker required for code execution isolation — dependency on Docker runtime

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| No auth for v1 | Focus on core agent loop quality, not user management | — Pending |
| Uploads + web search only for v1 | Connected services (Drive, Notion) add OAuth complexity without proving core value | — Pending |
| Multi-model from day one | Different agents need different strengths; avoids vendor lock-in | — Pending |
| Docker sandbox for execution | Security non-negotiable; `--network none` prevents data exfiltration | — Pending |
| SaaS + self-hosted deployment | SaaS for growth, self-hosted for enterprise customers who need data control | — Pending |

---
*Last updated: 2026-03-01 after initialization*
