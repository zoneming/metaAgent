# Architecture Patterns

**Domain:** Self-evolving multi-agent AI system with chat UI
**Researched:** 2026-03-01
**Overall confidence:** MEDIUM-HIGH (based on training knowledge of established patterns; WebSearch/WebFetch unavailable for verification of latest framework versions)

---

## Recommended Architecture

The design doc's pipeline is sound. Below I refine it into a buildable, layered architecture with clear component boundaries, explicit data flow, API contracts, and build order.

### Architecture Philosophy

The system follows the **Orchestrator-Workers** pattern (well-established across Anthropic's agent building guide, LangGraph, AutoGen, and CrewAI). A central meta-controller classifies, plans, dispatches to specialized agents, evaluates results, and feeds learning back into strategy. This is the right pattern for this product because:

1. **Controllability** -- A central orchestrator means you can log, audit, and explain every decision. Critical for non-technical users who need transparency.
2. **Evolvability** -- The strategy manager can modify orchestration behavior without changing agent code.
3. **Testability** -- Each component has a single responsibility and can be tested in isolation.

### High-Level Architecture Diagram

```
                           +------------------+
                           |   React Frontend |
                           |  (Chat UI + HUD) |
                           +--------+---------+
                                    |
                              WebSocket / SSE
                              (streaming)
                                    |
                           +--------v---------+
                           |   FastAPI Gateway |
                           |  (HTTP + WS)     |
                           +--------+---------+
                                    |
                    +---------------v----------------+
                    |       Meta-Agent Controller    |
                    |  (session mgr, orchestration)  |
                    +---+-------+-------+-------+---+
                        |       |       |       |
               +--------v--+ +--v------+ +-----v--------+
               |   Task    | | Strategy| |   Memory     |
               | Classifier| | Manager | |   System     |
               +---------+-+ +--+------+ +--+-----------+
                         |      |            |
                    +----v------v------------v----+
                    |         Planner             |
                    | (LLM-based, strategy-aware) |
                    +----+-----------------------+
                         |
                    +----v-----------------------+
                    |    Execution Engine         |
                    |  (runs the plan steps)      |
                    +--+-----+-----+-----+------+
                       |     |     |     |
                  +----v+ +--v--+ +v---+ +v-----------+
                  | RAG | |Work-| |Tool| |  Sandbox   |
                  |Agent| | er  | |Rtr | |  Executor  |
                  +-----+ +-----+ +----+ +------------+
                                    |
                              +-----v-------+
                              | Tool Registry|
                              | (web search, |
                              |  file parse, |
                              |  API calls)  |
                              +-------------+
                         |
                    +----v-----------------------+
                    |    Evaluation Pipeline      |
                    |  Critic -> Scorer -> Store  |
                    +----------------------------+
```

---

## Component Boundaries

### Layer 1: Presentation (React Frontend)

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Chat Interface | Renders messages, accepts input | Business logic, LLM calls |
| Agent Activity HUD | Shows current step, agent working, progress | Decides what agents to use |
| Document Uploader | File upload, progress display | Parsing, embedding |
| Strategy Dashboard | Shows performance metrics, strategy state | Modifies strategies directly |

**Communication:** WebSocket for streaming agent responses + SSE fallback. REST for CRUD operations (upload docs, fetch history, get metrics).

### Layer 2: API Gateway (FastAPI)

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| WebSocket Manager | Manages persistent connections, routes messages | Agent orchestration |
| REST Endpoints | CRUD for conversations, documents, settings | LLM reasoning |
| Auth Middleware | (v2) Token validation, rate limiting | User management |
| Stream Serializer | Converts internal events to SSE/WS frames | Decides what to stream |

**Key design decision:** The API gateway is THIN. It authenticates, validates, and passes to the meta-controller. It does not contain orchestration logic. This separation means the meta-controller can be tested without HTTP.

### Layer 3: Meta-Agent Controller (The Brain)

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Session Manager | Tracks conversation state, manages context window | Persist to DB directly |
| Orchestration Loop | Coordinates classify -> plan -> execute -> evaluate | Execute individual tools |
| Event Emitter | Publishes events (step_started, agent_thinking, result_ready) | Render events to user |

**This is the most important component.** It is a state machine:

```
States: IDLE -> CLASSIFYING -> PLANNING -> EXECUTING -> EVALUATING -> RESPONDING -> IDLE
                                              |
                                              v (on failure)
                                          REPLANNING -> EXECUTING
```

The meta-controller MUST be async from day one. Every LLM call, every tool execution, every retrieval is an async operation. Use Python's `asyncio` throughout.

### Layer 4: Task Classifier

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Classifier | Determines task type (research, summarize, analyze, code, compare, creative) | Execute the task |
| Complexity Estimator | Rates complexity (simple/moderate/complex) to inform model selection | Choose the model |
| Intent Extractor | Pulls structured intent from natural language | Plan execution |

**Implementation:** Single LLM call with structured output (JSON mode). Use a fast/cheap model (e.g., GPT-4o-mini, Claude Haiku). Classification should take <1 second.

```python
class TaskClassification:
    task_type: str          # research, summarize, analyze, code, compare, creative
    complexity: str         # simple, moderate, complex
    requires_rag: bool      # needs document retrieval
    requires_web: bool      # needs web search
    requires_code: bool     # needs sandbox execution
    requires_tools: list    # specific tools needed
    confidence: float       # classifier confidence 0-1
```

**Build order note:** This is simple and standalone. Build early. Even a rule-based classifier works as a placeholder.

### Layer 5: Strategy Manager (Self-Evolution Engine)

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Strategy Loader | Loads current strategy for task type | Execute strategies |
| Strategy Updater | Adjusts strategies based on evaluation scores | Evaluate task output |
| Strategy Memory | Persists strategy configurations | Store conversation memory |
| Failure Pattern Detector | Identifies recurring failure patterns | Fix failures |

**Strategy is a configuration object, not code:**

```python
class Strategy:
    task_type: str
    preferred_model: str                # which LLM to use
    temperature: float                  # generation temperature
    retrieval_depth: int                # top_k for RAG
    max_planning_steps: int             # plan complexity limit
    requires_critic: bool               # whether to run evaluation
    requires_verification: bool         # whether to add verification step
    retry_on_low_score: bool            # auto-retry if score < threshold
    score_threshold: float              # minimum acceptable score
    tool_preferences: dict              # tool-specific settings
    last_updated: datetime
    update_history: list                # audit trail of changes
```

**Evolution rules are explicit, not magical:**
- Score < 0.7 three times in a row for task_type X -> increase retrieval_depth by 2
- Score < 0.5 -> switch to stronger model
- Sandbox errors > 30% for task_type -> add verification step
- Hallucination detected -> increase retrieval_depth, lower temperature

**Build order note:** Start with static strategies. Add evolution incrementally. The evolution logic is the product's core differentiator but does NOT need to work in v1 MVP -- static strategies that route correctly are sufficient to ship.

### Layer 6: Planner

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Plan Generator | Creates execution plan (ordered steps) from task + strategy | Execute steps |
| Plan Validator | Checks plan feasibility, catches impossible plans | Generate alternatives |
| Step Schema | Defines what a plan step looks like | Run steps |

**Plan is a list of typed steps:**

```python
class PlanStep:
    step_id: str
    step_type: str          # "rag_retrieve", "web_search", "llm_generate",
                            # "tool_call", "sandbox_execute", "synthesize"
    description: str        # human-readable description
    inputs: dict            # what this step needs
    depends_on: list[str]   # step_ids that must complete first
    agent: str              # which agent handles this
    timeout_seconds: int    # max execution time
```

**Key insight:** Steps that don't depend on each other CAN run in parallel. The execution engine should detect this. For example, RAG retrieval and web search can run simultaneously, then synthesis waits for both.

**Build order note:** Start with linear plans (step 1 -> step 2 -> step 3). Add parallel execution later. The planner is an LLM call that outputs JSON -- relatively quick to build.

### Layer 7: Execution Engine

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Step Runner | Executes individual plan steps by dispatching to agents | Decide what steps to run |
| Dependency Resolver | Determines which steps can run next | Create plans |
| Context Accumulator | Collects outputs from completed steps, builds context | Evaluate quality |
| Timeout Manager | Kills steps that exceed their timeout | Set timeouts |

**This is the async heart of the system.** Implementation pattern:

```python
async def execute_plan(plan: list[PlanStep]) -> ExecutionResult:
    context = {}
    completed = set()

    while not all_complete(plan, completed):
        # Find steps whose dependencies are satisfied
        ready = [s for s in plan if s.step_id not in completed
                 and all(d in completed for d in s.depends_on)]

        # Run ready steps in parallel
        results = await asyncio.gather(*[
            run_step(step, context) for step in ready
        ])

        # Accumulate results into context
        for step, result in zip(ready, results):
            context[step.step_id] = result
            completed.add(step.step_id)

            # Emit event for frontend
            emit("step_completed", step, result)

    return ExecutionResult(context=context)
```

**Build order note:** Build this AFTER the planner. It is the second most important component (after meta-controller). Start with sequential execution, add parallel later.

### Layer 8: Agent Pool

Agents are stateless workers. They receive a task, context, and tools -- they return a result.

| Agent | Responsibility | Tools Available |
|-------|---------------|-----------------|
| RAG Agent | Retrieve and rank documents from vector store | Vector store search, reranker |
| Worker Agent | General-purpose LLM reasoning (summarize, analyze, draft) | None (pure LLM) |
| Research Agent | Web search + synthesis | Web search tool |
| Code Agent | Generate and explain code | Sandbox executor |
| Critic Agent | Evaluate output quality against criteria | None (pure LLM) |

**Agent interface (all agents implement this):**

```python
class BaseAgent:
    async def execute(self, task: str, context: dict,
                      tools: ToolRouter) -> AgentResult:
        """
        task: what to do
        context: accumulated context from previous steps
        tools: permission-scoped tool router
        Returns: AgentResult with output, metadata, token usage
        """
```

**Key design:** Agents do NOT choose their own tools. The tool router is injected with only the tools the agent is permitted to use for this task. This prevents prompt injection escalation (design doc's security requirement).

**Build order note:** Start with Worker Agent (general LLM) and RAG Agent. These two cover 80% of use cases. Add specialized agents incrementally.

### Layer 9: Tool Router (Permission-Aware)

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Tool Registry | Catalogs available tools with metadata | Execute tools |
| Permission Gate | Checks if agent/user has access to tool | Define permissions |
| Execution Wrapper | Wraps tool calls with logging, timeout, error handling | Tool-specific logic |
| Audit Logger | Records every tool invocation | Analyze audit logs |

**Tool definition schema:**

```python
class ToolDefinition:
    name: str
    description: str
    parameters: dict            # JSON schema for inputs
    permission_level: str       # "public", "user", "admin"
    requires_sandbox: bool      # must run in Docker
    timeout_seconds: int
    rate_limit: int             # max calls per minute
```

**Permission resolution:** User context + agent type + task type -> allowed tools. This is a policy check, not a prompt instruction. The tool router physically prevents unauthorized access -- it is not just a "please don't" instruction to the LLM.

### Layer 10: Sandbox Executor

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Container Manager | Creates, monitors, destroys Docker containers | Decide what code to run |
| Code Injector | Writes code + data into container mount | Generate code |
| Output Collector | Reads stdout/stderr/files from container | Evaluate output quality |
| Resource Monitor | Enforces CPU, memory, time limits | Set limits (configured externally) |

**Security constraints (non-negotiable):**
- `--network none` (no internet access from sandbox)
- No host filesystem access (only temp mount)
- CPU and memory limits
- Automatic destruction after execution
- Timeout kill (default 30s, max 5min)

**Build order note:** This can be built independently. It is a self-contained module. Docker is the only dependency. Build it whenever a developer is available -- it has no dependencies on other components.

### Layer 11: Memory System

This is a composite system with three distinct stores:

| Store | Type | What It Stores | Queried By |
|-------|------|---------------|------------|
| Vector Store | Embeddings (ChromaDB/Qdrant) | Uploaded documents, past conversation chunks | RAG Agent |
| Episodic Memory | Structured DB (PostgreSQL) | Conversation history, task results, user preferences | Meta-Controller, Planner |
| Strategy Memory | Structured DB (PostgreSQL) | Strategy configs, evaluation scores, evolution history | Strategy Manager |

**Vector store** handles semantic similarity search for RAG. **Episodic memory** handles "what happened before" queries. **Strategy memory** handles "how should we approach this" queries.

**Key separation:** Vector store is for CONTENT retrieval (find relevant documents). Episodic memory is for CONTEXT retrieval (what did this user do before). Strategy memory is for BEHAVIOR retrieval (how should the system act). Mixing these causes confusion.

```python
class MemorySystem:
    vector_store: VectorStore       # ChromaDB or Qdrant
    episodic: EpisodicMemory        # PostgreSQL
    strategy: StrategyMemory        # PostgreSQL

    async def store_conversation(self, conversation): ...
    async def store_document(self, document): ...
    async def store_evaluation(self, task_type, score, context): ...
    async def recall_user_context(self, user_id, query): ...
    async def recall_documents(self, query, top_k): ...
    async def get_strategy(self, task_type): ...
```

**Build order note:** Vector store is needed for RAG (phase 2). Episodic memory is needed for multi-turn conversations (phase 2). Strategy memory is needed for self-evolution (phase 3+). Build them in that order.

### Layer 12: Evaluation Pipeline

| Component | Responsibility | Does NOT Do |
|-----------|---------------|-------------|
| Critic Agent | LLM-based quality assessment | Fix issues |
| Scoring Rubric | Defines evaluation criteria per task type | Generate rubrics |
| Benchmark Scorer | Computes numerical score from critic output | Update strategy |
| Score Store | Persists scores for trend analysis | Analyze trends |

**Evaluation criteria (per task type):**

```python
class EvaluationCriteria:
    task_type: str
    criteria: list[str]     # ["relevance", "accuracy", "completeness", "clarity"]
    weights: dict[str, float]  # {"relevance": 0.3, "accuracy": 0.4, ...}
    passing_score: float    # 0.7
```

**Critic prompt pattern:** Give the critic the original task, the output, and the rubric. Ask it to score each criterion 0-1 with explanation. This is one LLM call with structured output.

**Build order note:** Critic is high-value, low-effort. A single LLM call that scores output. Build it in the same phase as the core agent loop. Without evaluation, there is no self-evolution.

---

## Data Flow

### Primary Request Flow

```
User message
    |
    v
[1] API Gateway receives message via WebSocket
    |-- Validates session
    |-- Emits: "message_received"
    |
    v
[2] Meta-Controller begins orchestration
    |-- Loads user context from Episodic Memory
    |-- Emits: "processing_started"
    |
    v
[3] Task Classifier analyzes message
    |-- Input: message + conversation history
    |-- Output: TaskClassification (type, complexity, requirements)
    |-- Emits: "task_classified" (type shown in HUD)
    |
    v
[4] Strategy Manager loads strategy
    |-- Input: task_type from classifier
    |-- Output: Strategy (model, params, settings)
    |-- No event (internal)
    |
    v
[5] Planner creates execution plan
    |-- Input: message + classification + strategy + user context
    |-- Output: list[PlanStep] with dependencies
    |-- Emits: "plan_created" (steps shown in HUD)
    |
    v
[6] Execution Engine runs plan
    |-- For each step (respecting dependencies, parallelizing where possible):
    |   |
    |   |-- [6a] RAG Retrieval (if needed)
    |   |   Input: query derived from task
    |   |   Output: relevant document chunks
    |   |   Emits: "retrieving_documents" -> "documents_found"
    |   |
    |   |-- [6b] Web Search (if needed, can parallel with 6a)
    |   |   Input: search queries from planner
    |   |   Output: web results
    |   |   Emits: "searching_web" -> "search_complete"
    |   |
    |   |-- [6c] Worker/Research Agent processes
    |   |   Input: task + context from 6a/6b + strategy params
    |   |   Output: generated response
    |   |   Emits: "agent_thinking" -> streaming tokens -> "agent_done"
    |   |
    |   |-- [6d] Sandbox Execution (if needed)
    |   |   Input: code from agent
    |   |   Output: execution result
    |   |   Emits: "executing_code" -> "code_result"
    |
    v
[7] Critic evaluates output
    |-- Input: original task + final output + rubric
    |-- Output: EvaluationResult (scores per criterion, overall score)
    |-- Emits: "evaluating" -> "evaluation_complete"
    |
    v
[8] Strategy Update (async, non-blocking)
    |-- Input: task_type + evaluation score
    |-- If score < threshold: adjust strategy
    |-- Emits: nothing (background)
    |
    v
[9] Memory Store (async, non-blocking)
    |-- Store conversation in episodic memory
    |-- Store any new embeddings in vector store
    |-- Store evaluation in strategy memory
    |
    v
[10] Response delivered to user via WebSocket stream
     |-- Final formatted response
     |-- Evaluation metadata (optional, for power users)
```

### Where RAG Context Enters

RAG context enters at step 6a, BEFORE the worker agent processes the task. The planner decides whether RAG is needed (based on classifier output: `requires_rag: true`). The RAG agent's output becomes part of the context dict that the worker agent receives.

```
Planner decides: "Step 1: retrieve docs, Step 2: synthesize with docs"
Step 1 output -> context["documents"] = [chunk1, chunk2, ...]
Step 2 input includes context["documents"] in its prompt
```

### How Critic Feeds Back Into Strategy

The feedback loop is **asynchronous and batched**, not synchronous per-request:

```
Per request: Critic scores output -> score stored in strategy memory
Background job (or threshold trigger):
  Strategy Manager reads recent scores for task_type
  If pattern detected (3+ low scores): adjust strategy
  Strategy change logged with reason
  Next request of that type uses updated strategy
```

This is important: strategy updates should NOT block the response to the user. The user gets their answer immediately. Strategy evolution happens in the background.

### Event Stream (Frontend Real-Time Updates)

Every component emits structured events that flow to the frontend:

```python
class AgentEvent:
    event_type: str         # "step_started", "agent_thinking", "tokens", "step_completed"
    step_id: str            # which plan step
    agent: str              # which agent
    data: dict              # event-specific payload
    timestamp: datetime
```

The frontend subscribes to these events via WebSocket and renders them as the "agent thinking" UI -- showing what step is active, what agent is working, streaming partial responses.

---

## API Design

### Recommendation: WebSocket Primary + REST Secondary

| Use Case | Protocol | Why |
|----------|----------|-----|
| Chat messages (send/receive) | WebSocket | Bidirectional, streaming tokens, real-time agent events |
| Agent activity events | WebSocket (same connection) | Low-latency, ordered events |
| Document upload | REST (POST /api/documents) | Standard file upload pattern |
| Conversation history | REST (GET /api/conversations) | Standard CRUD |
| Settings/preferences | REST (GET/PUT /api/settings) | Standard CRUD |
| Strategy dashboard | REST (GET /api/strategies) | Read-only, polling OK |
| Health check | REST (GET /api/health) | Standard |

**Why WebSocket over SSE for the primary channel:**
- SSE is server-to-client only. Chat requires bidirectional communication.
- WebSocket allows sending new messages while streaming a response.
- WebSocket supports binary data (future: file chunks, images).
- SSE has reconnection quirks with some proxies.

**SSE as fallback:** For environments where WebSocket fails (corporate proxies), implement SSE as a degraded fallback for response streaming, with REST POST for sending messages.

### WebSocket Message Protocol

```typescript
// Client -> Server
interface ClientMessage {
  type: "chat_message" | "cancel" | "feedback" | "ping";
  conversation_id: string;
  payload: {
    content?: string;           // for chat_message
    attachments?: string[];     // document IDs
  };
}

// Server -> Client
interface ServerMessage {
  type: "agent_event" | "token" | "response_complete" | "error" | "pong";
  conversation_id: string;
  payload: {
    event_type?: string;        // for agent_event
    step_id?: string;
    agent?: string;
    content?: string;           // for token streaming
    metadata?: object;
  };
}
```

### REST API Surface

```
POST   /api/conversations                    Create conversation
GET    /api/conversations                    List conversations
GET    /api/conversations/:id                Get conversation with messages
DELETE /api/conversations/:id                Delete conversation

POST   /api/conversations/:id/messages       Send message (non-WS fallback)
GET    /api/conversations/:id/messages       Get message history

POST   /api/documents                        Upload document
GET    /api/documents                        List documents
DELETE /api/documents/:id                    Delete document

GET    /api/strategies                       Get strategy states (dashboard)
GET    /api/strategies/:task_type/history     Get evolution history

GET    /api/health                           Health check
```

### Showing Agent "Thinking" to Users

The key UX insight: non-technical users want to see WHAT is happening, not HOW. Show steps, not internals.

**Event types to render in UI:**

| Event | UI Rendering |
|-------|-------------|
| `task_classified` | "Understanding your request..." -> "Got it, this is a research task" |
| `plan_created` | Show numbered steps: "1. Search documents 2. Search web 3. Synthesize" |
| `step_started` | Highlight active step, show spinner |
| `retrieving_documents` | "Searching your documents..." |
| `searching_web` | "Searching the web..." |
| `agent_thinking` | Show thinking indicator (subtle animation) |
| `tokens` | Stream response text character by character |
| `step_completed` | Check mark on step, move to next |
| `evaluating` | "Checking quality..." (optional, can hide) |
| `response_complete` | Final response rendered, steps summary collapsed |

**Implementation:** The meta-controller emits these events. The API gateway forwards them over WebSocket. The React frontend has an event reducer that updates UI state.

---

## Patterns to Follow

### Pattern 1: Dependency Injection for All Components

**What:** Every component receives its dependencies via constructor, never imports them directly.

**Why:** Testability. You can test the meta-controller with mock agents. You can test agents with mock tools. You can swap implementations without changing consumers.

```python
# Good: injectable
class MetaController:
    def __init__(self, classifier, planner, execution_engine,
                 evaluator, strategy_manager, memory):
        ...

# Bad: hard-coded
class MetaController:
    def __init__(self):
        self.classifier = TaskClassifier()  # Can't test with mock
        self.planner = Planner()            # Can't swap implementation
```

### Pattern 2: Event-Driven Internal Communication

**What:** Components communicate through typed events, not direct method calls for cross-cutting concerns (logging, UI updates, metrics).

**Why:** The frontend needs real-time updates. Metrics need to be collected. Logging needs to happen. Threading these through every method call creates spaghetti. Events decouple producers from consumers.

```python
class EventBus:
    async def emit(self, event: AgentEvent): ...
    def subscribe(self, event_type: str, handler: Callable): ...

# Components emit events
await self.events.emit(AgentEvent(type="step_started", step_id="1", ...))

# Gateway subscribes and forwards to WebSocket
event_bus.subscribe("*", lambda e: ws_manager.broadcast(e))
```

### Pattern 3: Structured LLM Output Everywhere

**What:** Every LLM call that returns data (not prose) uses structured output (JSON mode / function calling / Pydantic models).

**Why:** Parsing free-text LLM output is fragile. JSON mode is reliable and supported by all major providers. Use Pydantic models for validation.

```python
# Classifier returns structured output
classification = await llm.generate(
    prompt=classify_prompt,
    response_model=TaskClassification  # Pydantic model
)
# classification.task_type is guaranteed to be a valid string
```

### Pattern 4: Provider Abstraction Layer

**What:** Wrap all LLM calls behind a unified interface. Never call OpenAI/Anthropic/etc. directly from business logic.

**Why:** Multi-model support is a requirement. Strategy manager needs to switch models. Different agents may use different providers. A single abstraction handles routing, retries, token counting, and cost tracking.

```python
class LLMProvider:
    async def generate(self, prompt, model, temperature,
                       response_model=None, stream=False) -> LLMResponse:
        """Unified interface. Routes to appropriate provider."""

    async def stream(self, prompt, model, temperature) -> AsyncIterator[str]:
        """Streaming interface for token-by-token output."""
```

### Pattern 5: Idempotent Step Execution

**What:** Plan steps can be retried safely. If a step fails, re-running it produces the same result (or a valid new result) without side effects.

**Why:** Network failures, LLM timeouts, and Docker issues happen. The execution engine needs to retry failed steps. If steps have side effects (sent an email, deleted a file), retrying is dangerous.

**Implementation:** Steps that have side effects are explicitly marked and handled differently (confirmation required, no auto-retry).

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Monolithic Orchestrator

**What:** Putting all logic (classification, planning, execution, evaluation) in a single class/file.
**Why bad:** Becomes untestable, unmodifiable, and incomprehensible after 1000+ lines. Every change risks breaking everything.
**Instead:** Separate each concern into its own module with a clean interface. The meta-controller COORDINATES -- it does not IMPLEMENT classification, planning, or evaluation.

### Anti-Pattern 2: LLM-as-Router

**What:** Using an LLM call to decide which component to invoke at each step, dynamically.
**Why bad:** Unpredictable, slow, expensive, and impossible to debug. If the LLM decides wrong, you have no recourse. Every "decision" costs tokens and latency.
**Instead:** Use the LLM for PLANNING (create the full plan up front), then execute the plan deterministically. The plan is inspectable, debuggable, and retryable.

### Anti-Pattern 3: Shared Mutable State Between Agents

**What:** Agents reading/writing to a shared state dictionary during execution.
**Why bad:** Race conditions in parallel execution. Agent A reads state, Agent B modifies it, Agent A writes stale results. Impossible to reproduce bugs.
**Instead:** Each agent receives immutable context, returns its output. The execution engine accumulates results. Only the engine writes to context.

### Anti-Pattern 4: Synchronous Evaluation Blocking Response

**What:** Making the user wait for the critic to evaluate before showing the response.
**Why bad:** Adds 2-5 seconds of latency for quality scoring that the user does not see.
**Instead:** Stream the response to the user immediately. Run evaluation asynchronously. If score is critically low, notify (but don't block).

### Anti-Pattern 5: Storing Raw LLM Conversations as Memory

**What:** Dumping entire conversation transcripts into the vector store.
**Why bad:** Low signal-to-noise ratio. "Hello, can you help me?" is noise. Retrieval quality degrades as noise accumulates.
**Instead:** Extract and embed SUMMARIES and KEY FACTS from conversations. Store structured metadata (task type, outcome, preferences) in episodic memory. Only embed semantically meaningful content.

### Anti-Pattern 6: God-Agent That Does Everything

**What:** A single "worker agent" that handles research, code, analysis, summarization with one giant prompt.
**Why bad:** Prompt becomes huge, quality degrades, can't tune per task type, can't use different models for different tasks.
**Instead:** Specialized agents with focused prompts. The planner routes to the right agent. Each agent is small and excellent at one thing.

---

## Build Order (Dependency-Driven)

### Phase 1: Foundation (Must Build First)

These components have no dependencies and everything else depends on them.

```
1. LLM Provider Abstraction    -- everything calls LLMs
2. Event Bus                    -- everything emits events
3. Configuration System         -- everything reads config
4. Database Schema              -- storage depends on schema
```

### Phase 2: Core Pipeline (Build Second)

These form the minimum viable agent loop. Build in this order because each depends on the previous.

```
5. Task Classifier              -- depends on: LLM Provider
6. Planner                      -- depends on: LLM Provider, Task Classifier output
7. Worker Agent (basic)         -- depends on: LLM Provider
8. Execution Engine (sequential)-- depends on: agents, event bus
9. Meta-Controller              -- depends on: all above, event bus
10. FastAPI Gateway + WebSocket -- depends on: meta-controller, event bus
```

After this phase, you have: User sends message -> classified -> planned -> executed by worker agent -> response streamed back. No RAG, no tools, no evolution. But the full pipeline works end-to-end.

### Phase 3: Retrieval and Tools (Build Third)

These extend the pipeline with real capabilities.

```
11. Vector Store + Embedding    -- depends on: database
12. RAG Agent                   -- depends on: vector store
13. Document Upload + Processing-- depends on: vector store
14. Tool Registry               -- depends on: configuration
15. Tool Router (permissions)   -- depends on: tool registry
16. Web Search Tool             -- depends on: tool router
17. Sandbox Executor (Docker)   -- standalone, can parallel with above
```

After this phase, you have: RAG retrieval, web search, and sandboxed code execution working through the pipeline.

### Phase 4: Evaluation and Evolution (Build Fourth)

These complete the self-evolution loop.

```
18. Critic Agent                -- depends on: LLM Provider
19. Scoring Rubric System       -- depends on: database
20. Evaluation Pipeline         -- depends on: critic, scorer
21. Strategy Memory             -- depends on: database
22. Strategy Manager            -- depends on: strategy memory, evaluation pipeline
23. Failure Pattern Detector    -- depends on: strategy memory
```

After this phase, you have: The full self-evolving loop. Output is evaluated, scores are tracked, strategies adapt.

### Phase 5: Polish and Scale (Build Last)

```
24. Episodic Memory (user context)  -- depends on: database, conversation history
25. Parallel Execution Engine       -- depends on: execution engine working sequentially
26. Multi-Agent Debate              -- depends on: multiple agents working
27. Strategy Dashboard (React)      -- depends on: strategy memory API
28. Auth + Multi-User (v2)          -- depends on: everything working for single user
```

### Build Order Visualization

```
Phase 1 (Foundation):     [LLM Provider] [Event Bus] [Config] [DB Schema]
                               |              |          |         |
Phase 2 (Core Pipeline):  [Classifier] -> [Planner] -> [Worker] -> [Engine] -> [Controller] -> [API+WS]
                                                                                    |
Phase 3 (Retrieval):      [VectorStore] -> [RAG] -> [DocUpload]    [ToolRegistry] -> [ToolRouter] -> [WebSearch]
                                                                    [Sandbox] (parallel)
                                                                                    |
Phase 4 (Evolution):      [Critic] -> [Scorer] -> [EvalPipeline] -> [StrategyMem] -> [StrategyMgr]
                                                                                    |
Phase 5 (Scale):          [EpisodicMem] [ParallelExec] [MultiAgent] [Dashboard] [Auth]
```

---

## Scaling Considerations

### Must Be Async From Day One

| Component | Why Async | Consequence If Sync |
|-----------|-----------|---------------------|
| LLM Provider | LLM calls take 1-30 seconds | Blocks entire server on every call |
| Execution Engine | Multiple steps, some parallel | Sequential = 3x slower for multi-step tasks |
| Tool Router | External API calls have variable latency | One slow tool blocks everything |
| Sandbox Executor | Docker operations take seconds | Server hangs during code execution |
| Vector Store | Embedding search has variable latency | Blocks response pipeline |
| WebSocket Manager | Must handle N concurrent users | One user blocks all others |

**Rule:** Every function that touches I/O (LLM, DB, Docker, HTTP, filesystem) MUST be `async def`.

### Task Queue for Heavy Work

Use Celery or arq (lightweight async task queue) for:
- Document processing (upload -> chunk -> embed) -- can take minutes for large PDFs
- Strategy evolution calculations -- can be batched
- Benchmark runs -- long-running evaluations

Do NOT use task queue for:
- Chat message processing -- must be low-latency
- Token streaming -- must be real-time
- Agent events -- must be immediate

### Database Scaling Path

| Scale | PostgreSQL | Vector Store | What Changes |
|-------|-----------|--------------|-------------|
| 1-100 users | Single instance, fine | ChromaDB (embedded), fine | Nothing |
| 100-1K users | Connection pooling (asyncpg) | Qdrant (standalone) | Switch vector store |
| 1K-10K users | Read replicas | Qdrant cluster | Add read replicas |
| 10K+ users | Partitioning by user | Qdrant sharded | Shard everything |

**Day one recommendation:** PostgreSQL + ChromaDB. Both are simple to set up and sufficient for the first 100 users. Migrate to Qdrant when you need to.

### Stateless Components for Horizontal Scaling

The following MUST be stateless (no in-memory state between requests):
- API Gateway (use Redis for session if needed)
- Task Classifier
- Planner
- All Agents
- Evaluation Pipeline

The following are STATEFUL (scale vertically or use external services):
- WebSocket Manager (needs connection state -- use Redis pubsub for multi-instance)
- Memory System (database -- scales via DB scaling)
- Event Bus (use Redis pubsub for multi-instance)

---

## Technology Mapping

| Component | Recommended Technology | Rationale |
|-----------|----------------------|-----------|
| API Framework | FastAPI | Already decided. Async-native, WebSocket support, Pydantic integration |
| WebSocket | FastAPI WebSockets + starlette | Native, no extra dependency |
| Task Queue | arq (or Celery) | arq is async-native, lighter than Celery; Celery if complex scheduling needed |
| Database | PostgreSQL + asyncpg | Robust, async driver, JSON support for flexible schemas |
| Vector Store | ChromaDB (start) -> Qdrant (scale) | ChromaDB: zero-config start. Qdrant: production-grade |
| LLM Clients | litellm or custom abstraction | litellm supports 100+ models with unified API. Evaluate if abstraction is thin enough to own |
| Embeddings | OpenAI text-embedding-3-small (start) | Best cost/quality ratio. Can swap later |
| Docker SDK | docker-py (aiodocker for async) | Official Python Docker SDK |
| Event Bus | In-process (start) -> Redis pubsub (scale) | No infra needed at start |
| Frontend | React + TypeScript | Already decided |
| State Management | Zustand or Redux Toolkit | Zustand: simpler. RTK: more structured |
| Streaming UI | Custom WebSocket hook | Standard pattern, no library needed |

---

## Confidence Notes

| Finding | Confidence | Reasoning |
|---------|-----------|-----------|
| Orchestrator-Workers pattern recommendation | HIGH | Well-established across Anthropic, LangGraph, AutoGen, CrewAI. Design doc already uses this. |
| WebSocket for streaming | HIGH | Industry standard for chat + streaming AI applications |
| Async-first requirement | HIGH | FastAPI is async-native; LLM calls are I/O-bound by definition |
| ChromaDB -> Qdrant migration path | MEDIUM | Based on training data. Verify current ChromaDB production-readiness and Qdrant pricing. |
| litellm for multi-model | MEDIUM | Popular as of training cutoff. Verify current status, alternatives (e.g., aisuite, openrouter). |
| arq over Celery | MEDIUM | arq is simpler and async-native but less battle-tested. Celery is safer if team knows it. |
| Event-driven internal comms | HIGH | Standard pattern for real-time AI applications |
| Strategy evolution as config, not code | HIGH | Design doc aligns. All major self-improving systems use parameterized strategies. |

---

## Sources

- Design doc: `/Users/joey/Workspace/Apps/metaAgent/dev-doc.md` (project's own architecture document)
- Project spec: `/Users/joey/Workspace/Apps/metaAgent/.planning/PROJECT.md`
- Anthropic's "Building Effective Agents" guide (training knowledge, not live-verified -- patterns: orchestrator-workers, routing, chaining, parallelization)
- LangGraph multi-agent concepts (training knowledge -- supervisor, swarm, hierarchical patterns)
- AutoGen design patterns (training knowledge -- sequential, group chat, nested patterns)
- CrewAI architecture (training knowledge -- role-based agents, task delegation)
- FastAPI documentation (training knowledge -- WebSocket support, async patterns, dependency injection)

**Note:** WebSearch and WebFetch were unavailable during this research session. All framework-specific claims are based on training data (cutoff ~May 2025). Recommend verifying current versions and any breaking changes for: litellm, ChromaDB, Qdrant, arq, aiodocker before implementation begins.
