# Project Research Summary

**Project:** MetaAgent
**Domain:** Self-evolving multi-agent AI research assistant (chat-based, non-technical users)
**Researched:** 2026-03-02
**Confidence:** MEDIUM-HIGH

## Executive Summary

MetaAgent is a self-evolving multi-agent AI research assistant with a chat interface targeted at non-technical users. The expert consensus for building this type of system is clear: use an **Orchestrator-Workers** architecture with a custom-built meta-controller (not a framework like LangChain or CrewAI), route through a classify-plan-execute-evaluate pipeline, and layer self-evolution on top only after the evaluation infrastructure is proven reliable. The recommended stack is FastAPI (async Python backend) + Next.js/React (frontend) + LiteLLM (multi-model abstraction) + ChromaDB (vector store for v1) + SQLite (structured data for v1), communicating over WebSocket for real-time streaming. All four research tracks converge on this approach.

The recommended strategy is to build the system in strict dependency order: foundation infrastructure first (LLM abstraction, event bus, async pipeline), then the core chat experience with streaming, then RAG and web search capabilities that make it a research tool, then the evaluation pipeline, and finally the self-evolution engine. The primary differentiators -- visible self-improvement and agent transparency -- depend on a working evaluation pipeline, which depends on working RAG and search, which depends on a working chat pipeline. Skipping ahead is the most common failure mode in this space. The design doc's instinct to build a custom orchestrator is correct, but it underestimates the importance of streaming-first architecture, sandbox hardening, and the danger of enabling strategy evolution before evaluation is reliable.

The top risks are: (1) framework lock-in if LangChain or similar is adopted for orchestration -- build custom; (2) RAG that hallucinates confidently due to naive chunking and retrieval -- use semantic chunking and hybrid retrieval from day one; (3) self-evolution that degrades the system via noisy evaluations and aggressive strategy updates -- require many consistent signals before any strategy change and bound all parameter adjustments; (4) cost explosion from chaining 5-8 LLM calls per user query -- use tiered model routing and evaluation sampling from the start; (5) shipping research instead of product -- draw a hard line at what constitutes the shippable MVP.

## Key Findings

### Recommended Stack

The stack centers on Python async for the backend and React/TypeScript for the frontend, with deliberate "start simple, migrate later" choices for data infrastructure. See [STACK.md](./STACK.md) for full details.

**Core technologies:**
- **FastAPI + uvicorn**: Async-native backend with native WebSocket support, Pydantic integration, and auto-generated OpenAPI docs
- **Next.js + React + TypeScript + Tailwind**: Frontend with SSR capability, rich chat UI ecosystem, and rapid styling
- **LiteLLM**: Unified LLM interface across OpenAI, Anthropic, and open-source models -- avoids vendor lock-in; fall back to a thin custom wrapper if LiteLLM proves too heavy
- **ChromaDB (v1) -> Qdrant (scale)**: Embeddable vector store for development, with a planned migration path to production-grade Qdrant
- **SQLite (v1) -> PostgreSQL (v2)**: Zero-config embedded database via SQLAlchemy (async), making the migration painless when multi-user support arrives
- **Docker SDK**: Sandboxed code execution with hardened resource limits (memory, CPU, PID, timeout)
- **Tavily**: AI-native web search API for research queries
- **PyMuPDF + python-docx**: Document parsing for PDF and DOCX

**Critical stack decisions:**
- Do NOT use LangChain, CrewAI, or AutoGen for orchestration -- build a custom ~500-line meta-controller
- Do NOT use Pinecone or managed vector DBs for v1 -- operational overhead not justified before product-market fit
- Pin LLM model versions explicitly (e.g., `gpt-4o-2024-08-06`) -- never use aliases

### Expected Features

The feature landscape was analyzed against competitors (ChatGPT, Perplexity, NotebookLM, Relevance AI). See [FEATURES.md](./FEATURES.md) for the complete feature matrix with dependency graph.

**Must have (table stakes -- users leave without these):**
- Streaming responses, markdown rendering, conversation history, follow-up questions
- PDF/DOCX/TXT upload with drag-and-drop and progress indicators
- Web search integration with source citations and clickable links
- Stop generation, copy response, response regeneration
- Graceful error messages with auto-retry and rate limit communication

**Should have (differentiators -- where MetaAgent wins):**
- Self-evolution visibility: "getting smarter" indicators, quality score transparency, learning journal
- Agent transparency: step-by-step plan display, live execution progress, agent identity display
- User correction feedback loop: actionable corrections that influence future behavior
- Research preferences memory: system adapts to user patterns over time

**Defer to v2+:**
- Before/after quality comparisons (needs accumulated data)
- Topic expertise tracking, cross-session context (needs long-term memory infrastructure)
- Data visualization and file analysis (needs sandbox + charting)
- Voice I/O, image generation, real-time collaboration, gamification (anti-features)

**Anti-features (explicitly do NOT build):**
- Prompt engineering UI, agent builder / workflow editor, plugin marketplace
- "Choose your model" dropdown, chat personas, fine-tuning on user data

### Architecture Approach

The system follows an Orchestrator-Workers pattern with a central meta-controller state machine (IDLE -> CLASSIFYING -> PLANNING -> EXECUTING -> EVALUATING -> RESPONDING) that coordinates specialized, stateless agent workers. See [ARCHITECTURE.md](./ARCHITECTURE.md) for the full component breakdown, data flow, and API contracts.

**Major components (in build order):**
1. **LLM Provider Abstraction** -- unified interface to all LLM providers; never call provider SDKs directly from business logic
2. **Event Bus** -- typed event system for real-time frontend updates and cross-cutting concerns (logging, metrics)
3. **Meta-Agent Controller** -- the state machine brain that coordinates classify -> plan -> execute -> evaluate; must be async from day one
4. **Task Classifier** -- fast/cheap LLM call that determines task type, complexity, and required tools
5. **Planner** -- LLM-based plan generation with typed steps and dependency DAG for parallel execution
6. **Execution Engine** -- runs plan steps by dispatching to agent workers; handles dependencies, timeouts, context accumulation
7. **Agent Pool** -- stateless workers (RAG, Worker, Research, Code, Critic) with injected tool permissions
8. **Tool Router** -- permission-gated tool execution with audit logging; physically prevents unauthorized access
9. **Memory System** -- three separate stores: vector (content retrieval), episodic (context retrieval), strategy (behavior retrieval)
10. **Evaluation Pipeline** -- critic agent + scoring rubric + score storage; feeds strategy manager
11. **Strategy Manager** -- configuration-based self-evolution with bounded adjustments and slow update cadence

**Key architectural patterns to follow:**
- Dependency injection for all components (testability)
- Event-driven internal communication (decoupling)
- Structured LLM output everywhere (Pydantic models, JSON mode)
- Idempotent step execution (safe retries)
- Plan-then-execute (not LLM-as-router)

### Critical Pitfalls

Fifteen pitfalls were identified across critical, moderate, and minor severity. See [PITFALLS.md](./PITFALLS.md) for full analysis with prevention strategies.

**Top 5 pitfalls with prevention:**

1. **Framework Gravity Well** -- Adopting LangChain/CrewAI leads to a 2-4 week rewrite at month 2-3. Prevention: build a custom meta-controller (~500 lines). Use provider SDKs directly. Extract only specific utilities (text splitters) from frameworks if needed.

2. **RAG That Hallucinates Confidently** -- Wrong chunks retrieved, LLM blends training data with document context, users trust wrong answers. Prevention: semantic chunking (not fixed-size), hybrid retrieval (vector + BM25), citation enforcement (require exact quotes), confidence signaling to users.

3. **Self-Evolution That Makes System Worse** -- Noisy evaluations cause strategy drift, recency bias, and reward hacking. Prevention: require 20-50 consistent evaluations before any strategy change, bound all parameter adjustments (e.g., retrieval depth 3-10, not 1-100), version strategies with rollback, separate evaluator from evolver.

4. **Sandbox Escape and Resource Exhaustion** -- Design doc is missing memory limits, CPU limits, PID limits, and timeouts on Docker containers. Prevention: always use `--memory=256m --cpus=0.5 --pids-limit=100`, execution timeout of 30s, minimal base image, read-only filesystem with tmpfs for output.

5. **Cost Explosion from Multi-Model Chaining** -- 5-8 LLM calls per query at $0.05-0.25 per task = $1,500-7,500/month at 1000 tasks/day. Prevention: tiered model routing (Haiku for classification, Sonnet for generation), semantic caching, evaluation sampling (10-20%, not 100%), short-circuit planning for simple tasks, token budgets per task.

**Design doc corrections needed:**
- Strategy updates trigger on single low scores (should require N consistent signals)
- Sandbox executor lacks resource limits (must add before any deployment)
- Multi-agent debate listed as core feature (should defer to v2 or make opt-in)
- No streaming architecture in the sequential pipeline (must design for streaming from day one)

## Implications for Roadmap

Based on combined research across all four dimensions, here is the recommended phase structure. The ordering is driven by three constraints: (1) dependency chains (you cannot build evaluation without agents, agents without the pipeline, the pipeline without the LLM abstraction), (2) user value delivery (ship something useful at the earliest possible checkpoint), and (3) risk sequencing (prove the hardest technical bets early).

### Phase 1: Foundation and Core Pipeline
**Rationale:** Everything depends on the async infrastructure, LLM abstraction, event bus, and the basic classify-plan-execute loop. Building these correctly (async-first, streaming-first, dependency-injected) prevents costly rewrites later. This is where Pitfall #1 (framework gravity) and Pitfall #8 (latency cascades) are either avoided or locked in.
**Delivers:** A working chat UI where a user sends a message, it gets classified, a plan is generated, a worker agent executes, and the response streams back in real time. No RAG, no tools, no evolution -- but the full pipeline works end-to-end.
**Features addressed:** TS-1 (streaming), TS-2 (markdown), TS-3 (conversation history), TS-4 (follow-ups), TS-5 (copy), TS-6 (new conversation), TS-7 (stop generation), TS-17-18 (output quality), TS-19 (regeneration), TS-20-22 (error handling)
**Pitfalls addressed:** #1 (custom orchestration, not framework), #4 (sandbox hardening), #5 (cost instrumentation + tiered routing), #8 (async + streaming architecture), #12 (prompt injection foundations), #14 (multi-model adapter layer)
**Stack elements:** FastAPI, uvicorn, Pydantic, LiteLLM, React/Next.js/TypeScript/Tailwind, WebSocket, SQLite, Docker SDK (hardened)

### Phase 2: Knowledge Layer (RAG + Web Search)
**Rationale:** Document Q&A and web search are what make this a research tool instead of a chatbot wrapper. This is the reason users come. RAG quality depends heavily on chunking and retrieval strategy, and this is where Pitfall #2 (RAG hallucination) must be confronted head-on.
**Delivers:** Users can upload PDFs/DOCX/TXT, ask questions about them, and get cited answers. Web search integration provides current information. The system is now a functional research assistant.
**Features addressed:** TS-9 (PDF Q&A), TS-10 (multi-file upload), TS-11 (drag-and-drop), TS-12 (file type support), TS-13 (upload progress), TS-14 (web search), TS-15 (citations), TS-16 (clickable links)
**Pitfalls addressed:** #2 (semantic chunking, hybrid retrieval, citation enforcement), #6 (progressive disclosure UI), #11 (layout-aware PDF parsing), #13 (start with ChromaDB, use abstraction layer)
**Stack elements:** ChromaDB, OpenAI embeddings, PyMuPDF, python-docx, Tavily, sentence-transformers (local option)

**THIS IS THE FIRST SHIPPABLE CHECKPOINT.** After Phase 2, the product delivers real value. Ship it. Phases 3+ add intelligence but are not required for a usable research assistant.

### Phase 3: Evaluation and Agent Transparency
**Rationale:** Before self-evolution can work, the evaluation infrastructure must be built and proven reliable. This phase adds the critic agent, scoring rubrics, and the golden evaluation set. It also surfaces the agent pipeline to users (the primary differentiator), showing plan steps, live progress, and agent identities.
**Delivers:** Users see what the system is doing (agent transparency HUD). Output quality is measured and tracked. A golden evaluation set validates RAG and response quality. The foundation for self-evolution is laid.
**Features addressed:** D-6 (plan display), D-7 (live progress), D-8 (agent identity), D-2 (quality scores), D-5 (user correction feedback loop)
**Pitfalls addressed:** #3 (build evaluation BEFORE evolution), #7 (testing tiers established), #15 (golden eval set + multi-dimensional evaluation)
**Stack elements:** RAGAS evaluation framework, critic agent (LLM-based), scoring rubric system

### Phase 4: Self-Evolution Engine
**Rationale:** Only after evaluation is reliable can strategy evolution be safely enabled. This is MetaAgent's core differentiator -- but shipping it prematurely causes Pitfall #3 (system degradation). Build with conservative defaults: slow evolution, bounded adjustments, strategy versioning.
**Delivers:** The system visibly improves over time. Users see a learning journal, "getting smarter" indicators, and improved performance on repeated task types. Memory system handles user preferences.
**Features addressed:** D-1 ("getting smarter"), D-3 (learning journal), D-10 (research preferences memory), D-15 (comparative tables), D-14 (export to PDF)
**Pitfalls addressed:** #3 (slow evolution, bounded adjustments, strategy versioning, A/B evaluation), #9 (memory decay, consolidation, capacity limits), #10 (ship checkpoint before adding more intelligence)
**Stack elements:** Strategy manager, strategy memory, episodic memory, memory consolidation jobs

### Phase 5: Power Features and Scale
**Rationale:** With the core product stable and self-evolving, add depth features for power users and prepare for multi-user scale.
**Delivers:** Sandboxed calculations, data visualization, topic expertise tracking, cross-session context, mobile responsiveness, PostgreSQL migration for multi-user.
**Features addressed:** D-17 (calculations), D-13 (data visualization), D-9 (source quality), D-4 (before/after), D-11 (topic expertise), D-12 (cross-session), D-16 (research briefs), D-18 (data file analysis), TS-8 (mobile)
**Pitfalls addressed:** #5 (cost optimization at scale -- caching, evaluation sampling), #8 (parallel execution engine), #13 (Qdrant migration if needed)
**Stack elements:** PostgreSQL, arq + Redis (task queue), Qdrant (vector DB migration), parallel execution engine

### Phase Ordering Rationale

- **Foundation before features**: The async/streaming/event-bus architecture is load-bearing infrastructure. Getting it wrong means rewriting everything built on top of it. All research tracks agree: async-first is non-negotiable for an LLM-based product.
- **RAG before evaluation**: You cannot evaluate output quality without having substantive output to evaluate. RAG + web search produce research-quality answers that are worth evaluating.
- **Evaluation before evolution**: All pitfalls research, architecture research, and the design doc's own structure agree: self-evolution without reliable evaluation is a feedback loop that amplifies errors. This is the single most important sequencing decision.
- **Ship after Phase 2**: Pitfall #10 (research vs. product) explicitly warns against gating shipping on self-evolution. Phase 2 delivers a functional research assistant. Ship it, get users, collect feedback.
- **Features grouped by infrastructure dependency**: Document handling, web search, and citations are grouped together (Phase 2) because they all require the same RAG infrastructure. Agent transparency and evaluation are grouped (Phase 3) because they both need the event pipeline and critic agent.

### Research Flags

**Phases likely needing deeper research during planning:**
- **Phase 2 (Knowledge Layer):** RAG chunking strategies, hybrid retrieval implementation, and PDF parsing quality need hands-on experimentation. Chunking parameters (overlap, size, semantic boundary detection) are highly document-dependent and require iteration with real user documents.
- **Phase 3 (Evaluation):** Evaluation rubric design, critic prompt engineering, and RAGAS integration are areas with rapidly evolving best practices. Research the latest evaluation frameworks before implementation.
- **Phase 4 (Self-Evolution):** Strategy evolution thresholds, bounded adjustment ranges, and A/B evaluation methodology are novel territory with limited established patterns. This is the highest-risk phase technically.

**Phases with standard patterns (can skip deep research):**
- **Phase 1 (Foundation):** FastAPI + WebSocket + React chat UI is well-documented with established patterns. LLM provider abstraction, event bus, and task classification are straightforward.
- **Phase 5 (Scale):** PostgreSQL migration, task queues, and horizontal scaling are standard infrastructure work with extensive documentation.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM-HIGH | Core choices (FastAPI, React, Docker) are high confidence. LiteLLM and ChromaDB recommendations are medium -- verify current status before implementation. LLM pricing may have shifted. |
| Features | MEDIUM | Table stakes features are high confidence (well-established patterns). Differentiator value propositions are medium -- self-evolution visibility is an untested market hypothesis. Competitive landscape may have shifted since early 2025. |
| Architecture | MEDIUM-HIGH | Orchestrator-Workers pattern and component boundaries are high confidence (well-established). Specific implementation details (arq vs Celery, ChromaDB vs pgvector) are medium. |
| Pitfalls | HIGH | Core pitfalls (framework lock-in, RAG hallucination, self-evolution drift, cost explosion) are well-documented with consistent industry consensus. Specific thresholds (evaluation counts before strategy change) need tuning. |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **Live competitor verification needed:** Feature research is based on product states as of early 2025. ChatGPT, Perplexity, and NotebookLM may have added agent transparency or self-improvement features since then. Validate before finalizing differentiator strategy.
- **LiteLLM current status:** Fast-moving project. Verify it still fits, check for alternatives (aisuite, openrouter). If too heavy, the fallback (custom ~200-line wrapper) is straightforward.
- **ChromaDB production readiness:** Earlier versions had data loss issues. Verify current stability. pgvector is a viable alternative that eliminates an infrastructure component.
- **Evaluation framework selection:** RAGAS and DeepEval are both evolving rapidly. Research current state before Phase 3 implementation.
- **Self-evolution parameter tuning:** No established best practices for strategy evolution thresholds in production agent systems. Plan for significant experimentation in Phase 4.
- **Embedding model selection:** OpenAI text-embedding-3-small is recommended for v1, but local alternatives (sentence-transformers) are needed for self-hosted deployment. Test embedding quality on representative documents before committing.

## Sources

### Primary (HIGH confidence)
- Project design document: `/Users/joey/Workspace/Apps/metaAgent/dev-doc.md`
- Project specification: `/Users/joey/Workspace/Apps/metaAgent/.planning/PROJECT.md`
- Anthropic's "Building Effective Agents" guide (orchestrator-workers, routing, chaining patterns)
- Docker official documentation (container security hardening)
- FastAPI documentation (async patterns, WebSocket support, dependency injection)

### Secondary (MEDIUM confidence)
- LangGraph, AutoGen, CrewAI architecture patterns (training knowledge through early 2025)
- RAGAS evaluation framework documentation
- Industry post-mortems on LangChain adoption and RAG failure modes
- OWASP LLM Top 10 (prompt injection patterns)
- Published LLM API pricing (may be stale by months)

### Tertiary (needs validation)
- LiteLLM current API stability and provider coverage
- ChromaDB production readiness for persistent deployments
- Specific vector database performance comparisons at scale
- Self-evolution parameter ranges (novel territory, needs experimentation)

---
*Research completed: 2026-03-02*
*Ready for roadmap: yes*
