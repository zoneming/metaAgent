# Stack Research: MetaAgent

**Researched:** 2026-03-02
**Confidence:** MEDIUM-HIGH (based on architecture research findings + domain knowledge)

## Recommended Stack

### Backend Framework

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **FastAPI** | `fastapi` + `uvicorn` | Async-native, WebSocket support, auto OpenAPI docs, Python ecosystem. Confirmed in design doc and architecture research. | HIGH |
| **Pydantic v2** | `pydantic` | Data validation, settings management, typed interfaces between components. FastAPI integration is native. | HIGH |

**NOT recommended:**
- Flask/Django — synchronous by default, async is bolted on. Every LLM call is I/O-bound; sync would block.
- LiteStar — smaller ecosystem, fewer examples for AI workloads.

### Frontend

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **React + TypeScript** | `react` + `typescript` | Confirmed by user. Rich chat UI ecosystem. | HIGH |
| **Next.js** | `next` | SSR for landing/marketing, API routes for BFF pattern, deployment flexibility. | HIGH |
| **Tailwind CSS** | `tailwindcss` | Rapid UI development, consistent styling. | HIGH |

**Chat UI considerations:**
- WebSocket client for streaming agent responses
- Markdown rendering (react-markdown)
- Code syntax highlighting (highlight.js or shiki)
- File upload with drag-and-drop

### LLM Orchestration

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **LiteLLM** | `litellm` | Unified interface for OpenAI, Anthropic, open-source models. Avoids vendor lock-in. Handles retries, fallbacks. | MEDIUM-HIGH |
| **Custom thin wrapper** | (fallback) | If LiteLLM proves too heavy, a ~200-line adapter over provider SDKs. Design for swappability. | HIGH |

**NOT recommended:**
- LangChain — heavy abstraction, poor debugging, framework lock-in. Pitfalls research flags this as the #1 risk ("framework gravity well"). The design doc's custom controller approach is correct.
- CrewAI/AutoGen — opinionated multi-agent frameworks that conflict with MetaAgent's custom orchestration design.
- LlamaIndex — good for RAG-only, but MetaAgent needs broader orchestration.

### Vector Database (RAG)

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **ChromaDB** | `chromadb` | Easy to start, embeddable (no separate server for dev), Python-native. Good for v1. | MEDIUM |
| **Qdrant** | (migration target) | Production-grade, better performance at scale, filtering, hybrid search. Plan migration path from ChromaDB. | MEDIUM |

**NOT recommended for v1:**
- Pinecone — managed service, vendor lock-in, harder to self-host (conflicts with self-hosted requirement)
- pgvector — requires PostgreSQL setup, less optimized for vector-specific operations
- Weaviate — heavier infrastructure, more complexity than needed for v1

### Embedding Models

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **OpenAI text-embedding-3-small** | via API | Good quality/cost ratio, 1536 dimensions. Default for v1. | HIGH |
| **Sentence Transformers** | `sentence-transformers` | Local embedding option for self-hosted. all-MiniLM-L6-v2 or similar. | MEDIUM |

### Document Processing

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **PyMuPDF (fitz)** | `pymupdf` | Fast PDF parsing, text + image extraction, layout preservation. | HIGH |
| **python-docx** | `python-docx` | Word document parsing. | HIGH |
| **Unstructured** | `unstructured` | Multi-format document processing (PDF, DOCX, HTML, etc.). Heavier but comprehensive. | MEDIUM |

**Chunking strategy:**
- Semantic chunking (not fixed-size) — pitfalls research flags naive chunking as a common RAG failure
- Recursive character splitter as baseline, upgrade to semantic splitting

### Web Search

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **Tavily** | `tavily-python` | Built for AI agents, returns structured results with content extraction. | MEDIUM-HIGH |
| **SerpAPI** | (alternative) | Google search results, more established but less AI-native. | MEDIUM |
| **Brave Search API** | (alternative) | Good privacy story, reasonable pricing. | MEDIUM |

### Sandbox Execution

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **Docker SDK** | `docker` (Python SDK) | Programmatic container management. Design doc approach confirmed. | HIGH |

**Critical security additions** (from pitfalls research):
- `--network none` (in design doc)
- `--memory 256m` (MISSING from design doc)
- `--cpus 0.5` (MISSING from design doc)
- `--pids-limit 50` (MISSING from design doc)
- Execution timeout (10-30 seconds)
- Read-only filesystem where possible

### Database (Structured Data)

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **SQLite** | `aiosqlite` | Zero-config, embedded, async support. Perfect for v1 single-user/no-auth. | HIGH |
| **PostgreSQL** | (migration target) | When multi-user/auth is added in v2. | HIGH |
| **SQLAlchemy** | `sqlalchemy` (async) | ORM for database abstraction. Makes SQLite → PostgreSQL migration painless. | HIGH |

### Task Queue / Background Processing

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **arq** | `arq` | Async-native task queue built on Redis. Lightweight. | MEDIUM |
| **In-process asyncio** | (v1 start) | For v1 single-user, asyncio.create_task may suffice. Add arq when scaling. | HIGH |

### API Communication

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **WebSocket** | FastAPI WebSocket | Primary channel — streaming agent responses, agent "thinking" events, real-time progress. | HIGH |
| **REST** | FastAPI routes | Secondary — CRUD for documents, conversation history, settings. | HIGH |

### Testing

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **pytest** | `pytest` + `pytest-asyncio` | Standard Python testing. | HIGH |
| **RAGAS** | `ragas` | RAG evaluation framework — measures retrieval quality, faithfulness, answer relevancy. | MEDIUM |

### DevOps / Deployment

| Choice | Library | Rationale | Confidence |
|--------|---------|-----------|------------|
| **Docker Compose** | docker-compose | Local dev + self-hosted deployment. | HIGH |
| **Docker** | Dockerfile | Containerized deployment for SaaS. | HIGH |

## Stack Summary

```
Frontend:  Next.js + React + TypeScript + Tailwind
Backend:   FastAPI + Pydantic + uvicorn (async)
LLM:       LiteLLM (OpenAI + Anthropic + open-source)
Vectors:   ChromaDB (v1) → Qdrant (scale)
Embedding: OpenAI text-embedding-3-small + sentence-transformers (local)
Docs:      PyMuPDF + python-docx + Unstructured
Search:    Tavily API
Sandbox:   Docker SDK (hardened)
Database:  SQLite (v1) → PostgreSQL (v2)
Queue:     asyncio (v1) → arq + Redis (scale)
API:       WebSocket (streaming) + REST (CRUD)
Testing:   pytest + RAGAS
Deploy:    Docker Compose
```

## Version Pinning Notes

Verify these versions against current releases before implementation:
- FastAPI >= 0.110
- Pydantic >= 2.0
- LiteLLM — check latest (fast-moving project)
- ChromaDB >= 0.4
- PyMuPDF >= 1.23
- Docker SDK >= 7.0

## Roadmap Implications

1. **Phase 1:** FastAPI + WebSocket + React chat UI + LiteLLM + SQLite. Prove the pipeline works end-to-end.
2. **Phase 2:** ChromaDB + PyMuPDF + Tavily + Docker sandbox. Add knowledge and tools.
3. **Phase 3:** RAGAS evaluation + strategy storage. Build evaluation before self-evolution.
4. **Phase 4:** Strategy manager with bounded evolution. Only after evaluation is reliable.
