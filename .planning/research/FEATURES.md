# Feature Landscape

**Domain:** AI research assistant for non-technical users (chat-based, self-evolving)
**Researched:** 2026-03-01
**Confidence:** MEDIUM (based on training knowledge of products through early 2025; WebSearch/WebFetch unavailable for live verification)

## Methodology Note

This analysis draws on detailed knowledge of Perplexity AI, ChatGPT, Google NotebookLM, Relevance AI, CrewAI, AutoGen, Dust.tt, and Langbase as of early 2025. Products in this space evolve rapidly. Findings should be validated against current product states before final requirements lock. Feature categorizations reflect what **non-technical end users** expect, not developer/builder audiences.

---

## Table Stakes

Features users expect from any AI research assistant in 2025-2026. Missing any of these and users will leave for ChatGPT/Perplexity within minutes.

### Chat Experience

| # | Feature | Why Expected | Complexity | Notes |
|---|---------|--------------|------------|-------|
| TS-1 | **Streaming response** | Every competitor streams. Waiting for a complete response feels broken. Users expect to see text appear word-by-word. | Medium | SSE or WebSocket from FastAPI. Non-negotiable for perceived speed. |
| TS-2 | **Markdown rendering** | Users expect formatted output: headers, bold, lists, code blocks, tables. Plain text looks amateur. | Low | React markdown renderer (react-markdown or similar). |
| TS-3 | **Conversation history** | Users expect to scroll up and see prior messages. Losing context on refresh is a dealbreaker. | Medium | Persistent storage + session management. Even without auth, need local/session persistence. |
| TS-4 | **Follow-up questions** | Users expect the system to remember what was just discussed. "Tell me more about the second point" must work. | Low | Conversation context window management. Standard LLM chat pattern. |
| TS-5 | **Copy response** | One-click copy of any response (or portions). Users paste AI output into docs, emails, reports. | Low | Clipboard API. Per-message copy button. |
| TS-6 | **New conversation** | Clear way to start fresh. Users don't want previous research bleeding into new topics. | Low | UI button + backend session reset. |
| TS-7 | **Stop generation** | User must be able to halt a response mid-stream. If the AI goes off-track, waiting 30 seconds is painful. | Low | Cancel SSE stream, abort backend LLM call. |
| TS-8 | **Responsive on mobile** | Many users browse on phones. The chat UI must be usable (not perfect) on mobile viewports. | Medium | CSS responsive design. Not a native app, but the web UI must not break. |

### Document Handling

| # | Feature | Why Expected | Complexity | Notes |
|---|---------|--------------|------------|-------|
| TS-9 | **PDF upload and Q&A** | NotebookLM, ChatGPT, Perplexity all support this. "Upload a PDF, ask questions about it" is the baseline. | High | PDF parsing + chunking + vector embedding + retrieval. Core RAG pipeline. |
| TS-10 | **Multi-file upload** | Users have multiple documents on a topic. Uploading one at a time is friction. | Medium | Batch upload UI + parallel processing pipeline. |
| TS-11 | **Drag-and-drop upload** | Standard web UX. Click-to-browse alone feels dated. | Low | HTML5 drag-and-drop API. |
| TS-12 | **File type support: PDF, DOCX, TXT** | These three cover 90% of knowledge work documents. Missing DOCX alone loses enterprise users. | Medium | Multiple parsers needed (PyPDF2/pdfplumber, python-docx, plain text). |
| TS-13 | **Upload progress indicator** | Large PDFs take time to process (parse, chunk, embed). Users need to know it's working, not broken. | Low | Progress bar or spinner with status text. |

### Search and Retrieval

| # | Feature | Why Expected | Complexity | Notes |
|---|---------|--------------|------------|-------|
| TS-14 | **Web search integration** | Perplexity set the standard. Users expect AI to access current information, not just training data. | High | Search API integration (Tavily, SerpAPI, Brave, or similar) + result synthesis. |
| TS-15 | **Source citations** | Perplexity trains users to expect numbered citations. Unsourced claims feel untrustworthy. | Medium | Track which chunks/URLs informed each claim. Inline citation rendering. |
| TS-16 | **Clickable source links** | Citations must link to the original source (URL or document section). "Source: document.pdf" without a link is useless. | Low | URL rendering for web sources. Deep-link or page reference for uploaded docs. |

### Output Quality

| # | Feature | Why Expected | Complexity | Notes |
|---|---------|--------------|------------|-------|
| TS-17 | **Coherent multi-paragraph responses** | Users ask complex research questions. One-liner answers are insufficient. The system must produce structured, detailed responses. | Low | Prompt engineering + model selection. Not a feature to build, but a quality bar to maintain. |
| TS-18 | **Structured output formatting** | Tables, bullet lists, numbered steps. Research output needs structure, not walls of text. | Low | System prompt instructions + markdown rendering. |
| TS-19 | **Response regeneration** | "Try again" button. If the first answer is weak, users expect to get a different take without re-typing. | Low | Re-send same prompt with different temperature or seed. |

### Error Handling

| # | Feature | Why Expected | Complexity | Notes |
|---|---------|--------------|------------|-------|
| TS-20 | **Graceful error messages** | When LLM API fails, rate limits hit, or upload parsing breaks, users need a human-readable message, not a stack trace or silent failure. | Low | Error boundary UI + backend error classification. |
| TS-21 | **Retry on failure** | Transient LLM API errors should auto-retry. Users should not need to re-submit their question because of a 503. | Low | Backend retry with exponential backoff (tenacity or similar). |
| TS-22 | **Rate limit communication** | If the system is overloaded or API-limited, tell the user. Silent failures or infinite spinners erode trust instantly. | Low | Queue position or "please wait" messaging. |

---

## Differentiators

Features that create competitive advantage. Not expected (yet), but highly valued. These are where MetaAgent can win.

### Self-Evolution Visibility (PRIMARY DIFFERENTIATOR)

No consumer AI product today exposes its learning loop to users. This is MetaAgent's unique opportunity.

| # | Feature | Value Proposition | Complexity | Notes |
|---|---------|-------------------|------------|-------|
| D-1 | **"Getting smarter" indicators** | Show users that the system improved. "I adjusted my research depth for legal topics based on past results." Users feel the product is alive, not static. | Medium | UI component that surfaces strategy_manager updates in plain language. |
| D-2 | **Quality score transparency** | Show confidence/quality score per response. "How sure are you?" is a common user question. Answering it proactively builds trust. | Medium | Critic/evaluator score exposed to UI. Need calibrated scoring, not arbitrary numbers. |
| D-3 | **Learning journal** | User-accessible log: "I learned that financial research needs deeper source verification." Tangible proof of self-improvement. No competitor offers this. | Medium | Translate strategy_memory updates into human-readable entries. |
| D-4 | **Before/after comparisons** | "Your first legal research query scored 6/10. Similar queries now score 8.5/10." Concrete improvement evidence. | High | Requires historical scoring, comparable task matching, and meaningful metrics. |
| D-5 | **User correction feedback loop** | User says "that source is unreliable" or "this section is wrong" and the system incorporates the correction into future behavior. Not just thumbs up/down but actionable feedback. | High | Feedback taxonomy + strategy adjustment pipeline. Goes beyond simple RLHF thumbs up/down. |

### Agent Transparency (SECONDARY DIFFERENTIATOR)

ChatGPT is a black box. Perplexity shows sources but not process. Showing the "thinking" is a trust and engagement differentiator.

| # | Feature | Value Proposition | Complexity | Notes |
|---|---------|-------------------|------------|-------|
| D-6 | **Step-by-step plan display** | Before executing, show: "I'll search the web, then cross-reference with your uploaded docs, then synthesize." Users understand what's happening and why. | Medium | Render planner output as a visual step list. Perplexity shows "Searching..." but not the full plan. |
| D-7 | **Live execution progress** | As agents work, show which step is active: "Searching web... Found 8 sources. Analyzing documents... Synthesizing..." Feels like watching an expert work. | Medium | Real-time status updates from execution graph via SSE/WebSocket. |
| D-8 | **Agent identity display** | "Research Agent found 5 relevant papers. Critic Agent flagged 2 as low-relevance." Makes the multi-agent architecture tangible and trustworthy. | Low | UI labels on plan steps showing which agent handles each. |
| D-9 | **Source quality indicators** | Not just "here are sources" but "this source is highly relevant (peer-reviewed)" vs "this source is tangential (blog post)." Quality signals on retrieved content. | High | Source quality classification model or heuristics. No competitor does this well. |

### Memory and Personalization

| # | Feature | Value Proposition | Complexity | Notes |
|---|---------|-------------------|------------|-------|
| D-10 | **Research preferences memory** | System remembers: "This user prefers academic sources over news articles" or "always wants executive summaries first." Reduces repetitive instructions. | Medium | Preference extraction from interaction patterns + episodic_memory storage. |
| D-11 | **Topic expertise tracking** | "You've researched climate policy 12 times. I'll skip basic context and go deeper." Adapts depth to user's demonstrated knowledge level. | High | Topic modeling across conversation history + adaptive prompt construction. |
| D-12 | **Cross-session context** | "Last week you researched competitor X. Want me to compare with this new information?" Connects research threads across sessions. | High | Long-term memory retrieval + relevance matching across sessions. Requires careful UX to not feel creepy. |

### Output Richness

| # | Feature | Value Proposition | Complexity | Notes |
|---|---------|-------------------|------------|-------|
| D-13 | **Data visualization from research** | When research involves numbers (market sizes, trends, comparisons), auto-generate charts. Non-technical users can't make charts themselves. | High | Sandboxed code execution generating chart images or interactive Plotly/Chart.js embeds. |
| D-14 | **Export to structured formats** | "Export this research as a PDF report" or "Give me a slide outline." Research output needs to flow into deliverables. | Medium | PDF generation (WeasyPrint or similar), structured export templates. |
| D-15 | **Comparative analysis tables** | "Compare these 5 companies on revenue, market cap, and growth." Auto-structured comparison output. Users love tables they can paste into presentations. | Low | Prompt engineering for structured comparison + table rendering. |
| D-16 | **Research brief generation** | One-click generation of a structured research brief: executive summary, key findings, methodology, sources. Turns chat research into a deliverable document. | Medium | Template-based synthesis from conversation history + source metadata. |

### Sandboxed Code Execution (VISIBLE TO USER)

| # | Feature | Value Proposition | Complexity | Notes |
|---|---------|-------------------|------------|-------|
| D-17 | **"Let me calculate that" capability** | When research involves math, data analysis, or computation, the system runs code in sandbox and returns results. User never sees code. ChatGPT's Code Interpreter popularized this. | High | Already in architecture (sandbox_executor). Key: abstract away code, show only results. |
| D-18 | **Data file analysis** | Upload a CSV/Excel and ask questions. "What's the average revenue by region?" System writes and executes analysis code. | High | File parsing + code generation + sandbox execution + result presentation. |

---

## Anti-Features

Features to explicitly NOT build. Common mistakes in this domain that waste development time, confuse users, or create maintenance burden.

| # | Anti-Feature | Why Avoid | What to Do Instead |
|---|--------------|-----------|-------------------|
| AF-1 | **Prompt engineering UI** | Non-technical users don't understand prompts, temperatures, or system instructions. Exposing these creates confusion and support burden. | Hide all prompt engineering behind the task classifier and strategy manager. User just asks questions naturally. |
| AF-2 | **Agent builder / workflow editor** | This is a consumer research tool, not a developer platform. Visual agent builders (like Relevance AI, Langbase) serve technical audiences. Adding this splits focus fatally. | The multi-agent system is invisible infrastructure. Users see results, not plumbing. |
| AF-3 | **Plugin/extension marketplace** | Premature abstraction. Building a plugin system before the core product works is the #1 startup time-waste in AI tools. CrewAI and AutoGen target developers who build integrations. | Build specific, curated tool integrations (web search, document parsing) directly. No user-installable plugins. |
| AF-4 | **"Choose your model" dropdown** | Non-technical users don't know GPT-4 from Claude from Llama. Model selection is an implementation detail. Exposing it creates decision paralysis and support tickets. | Multi-model routing happens automatically via strategy manager. User never knows or cares which model answered. |
| AF-5 | **Chat personas / custom characters** | "Talk like a pirate" or "Be my sarcastic research buddy." Persona customization is a toy feature that signals unserious product. It dilutes the research-quality brand. | One consistent, professional research assistant persona. Reliable and trustworthy, not playful. |
| AF-6 | **Real-time collaboration** | PROJECT.md already scopes this out. Multi-cursor, shared chat sessions add enormous complexity for marginal value in a research context. Research is inherently solo. | Single-user sessions. Export/share results as documents instead. |
| AF-7 | **Voice input/output** | NotebookLM's podcast feature is novel but niche. Voice I/O adds accessibility value but enormous complexity (STT, TTS, latency). Wrong priority for v1. | Text-first. Defer voice to v2+ after core research quality is proven. |
| AF-8 | **Image generation** | DALL-E integration in ChatGPT is useful for creative tasks but irrelevant for research. "Generate an image of market trends" adds no research value. | Focus on data visualization (charts, tables) which actually serves research output. |
| AF-9 | **Autonomous long-running tasks** | "Go research this for 2 hours and email me the results." Async autonomous agents are unreliable today and impossible to debug when they fail. Users lose trust when they can't see what's happening. | Keep tasks interactive and visible. Longest operation should be < 2 minutes with live progress updates. |
| AF-10 | **Fine-tuning from user data** | Training custom models on user data is a privacy minefield, computationally expensive, and rarely better than good RAG + prompt engineering. | Use strategy_manager for behavioral adaptation. Use RAG for knowledge. Never fine-tune on user data. |
| AF-11 | **Social features (sharing, profiles, public research)** | Community features are a different product. Building "Twitter for AI research" dilutes the core tool value and adds moderation burden. | Export to PDF/markdown for sharing. Users share through their existing channels. |
| AF-12 | **Gamification (streaks, points, badges)** | Research is serious knowledge work. Gamification signals a toy product and repels the professional users MetaAgent targets. | Engagement comes from the product being genuinely useful, not from dopamine tricks. |

---

## Feature Dependencies

```
FOUNDATION LAYER (must build first):
  TS-1 Streaming ─────────────────────────────────┐
  TS-2 Markdown rendering ─────────────────────────┤
  TS-4 Follow-up questions ────────────────────────┤
  TS-6 New conversation ───────────────────────────┤
  TS-7 Stop generation ───────────────────────────┤
  TS-20 Error messages ────────────────────────────┤
                                                    ├──→ BASIC CHAT WORKS
  TS-3 Conversation history ───────────────────────┤
  TS-5 Copy response ─────────────────────────────┤
  TS-19 Response regeneration ─────────────────────┘

DOCUMENT LAYER (requires foundation):
  TS-11 Drag-and-drop ──→ TS-13 Upload progress ──→ TS-9 PDF Q&A ──→ TS-10 Multi-file
                                                      │
  TS-12 File type support ────────────────────────────┘
                                                      │
                                                      ↓
                                               D-18 Data file analysis
                                               (also requires sandbox)

SEARCH LAYER (requires foundation):
  TS-14 Web search ──→ TS-15 Citations ──→ TS-16 Clickable links
                        │
                        ↓
                  D-9 Source quality indicators

INTELLIGENCE LAYER (requires document + search):
  TS-9 PDF Q&A ───────────────────┐
  TS-14 Web search ───────────────┤
                                   ├──→ D-6 Plan display ──→ D-7 Live progress ──→ D-8 Agent identity
                                   │
                                   ├──→ D-2 Quality scores ──→ D-1 "Getting smarter"
                                   │                            │
                                   │                            ↓
                                   │                     D-3 Learning journal ──→ D-4 Before/after
                                   │
                                   └──→ D-5 User corrections

PERSONALIZATION LAYER (requires intelligence + history):
  TS-3 Conversation history ──→ D-10 Preferences memory ──→ D-11 Topic expertise
                                                             │
                                                             ↓
                                                      D-12 Cross-session context

OUTPUT LAYER (can build in parallel with intelligence):
  D-13 Data visualization (requires sandbox)
  D-14 Export to PDF
  D-15 Comparative tables (low-hanging fruit)
  D-16 Research brief generation (requires D-14 + conversation history)

SANDBOX (infrastructure, parallel with document/search):
  Docker sandbox ──→ D-17 Calculation capability ──→ D-18 Data file analysis
                                                     ──→ D-13 Data visualization
```

---

## MVP Recommendation

### Phase 1: Foundation (must ship first)

Priority: Get a working chat that can answer questions well.

1. **TS-1** Streaming responses
2. **TS-2** Markdown rendering
3. **TS-3** Conversation history (local/session persistence, no auth)
4. **TS-4** Follow-up questions
5. **TS-5** Copy response
6. **TS-6** New conversation
7. **TS-7** Stop generation
8. **TS-17** Coherent multi-paragraph responses (prompt engineering)
9. **TS-18** Structured output formatting
10. **TS-19** Response regeneration
11. **TS-20** Graceful error messages
12. **TS-21** Retry on failure
13. **TS-22** Rate limit communication

### Phase 2: Knowledge (the reason users come)

Priority: Documents + web search make it a research tool, not just a chatbot.

1. **TS-9** PDF upload and Q&A (core RAG pipeline)
2. **TS-11** Drag-and-drop upload
3. **TS-12** File type support (PDF, DOCX, TXT)
4. **TS-13** Upload progress indicator
5. **TS-14** Web search integration
6. **TS-15** Source citations
7. **TS-16** Clickable source links
8. **TS-10** Multi-file upload

### Phase 3: Agent Intelligence (the differentiator showcase)

Priority: Show users the multi-agent system and self-evolution. This is where MetaAgent stops being "another ChatGPT wrapper."

1. **D-6** Step-by-step plan display
2. **D-7** Live execution progress
3. **D-8** Agent identity display
4. **D-2** Quality score transparency
5. **D-1** "Getting smarter" indicators
6. **D-5** User correction feedback loop

### Phase 4: Power Features (depth and polish)

Priority: Deepen the research capability for power users.

1. **D-3** Learning journal
2. **D-10** Research preferences memory
3. **D-15** Comparative analysis tables
4. **D-14** Export to structured formats
5. **D-17** Sandboxed calculation capability
6. **D-9** Source quality indicators
7. **TS-8** Responsive mobile layout

### Defer to Post-MVP

- **D-4** Before/after comparisons (needs accumulated data)
- **D-11** Topic expertise tracking (needs usage history)
- **D-12** Cross-session context (needs long-term memory infrastructure)
- **D-13** Data visualization (complex, needs sandbox + charting)
- **D-16** Research brief generation (needs export + history)
- **D-18** Data file analysis (needs sandbox + file parsing)

---

## Competitive Positioning Matrix

How MetaAgent's feature set positions against key competitors:

| Capability | ChatGPT | Perplexity | NotebookLM | MetaAgent (planned) |
|------------|---------|------------|------------|---------------------|
| Chat quality | Excellent | Good | Good | Good (multi-model) |
| Web search | Yes | Excellent | No | Yes |
| Document Q&A | Yes (uploads) | Limited | Excellent | Yes (RAG) |
| Citations | Minimal | Excellent | Good (doc-scoped) | Yes (web + doc) |
| Agent transparency | None | Minimal ("searching...") | None | **Full pipeline visibility** |
| Self-improvement | None visible | None visible | None visible | **Core differentiator** |
| Memory | Basic (memories feature) | None | Session only | **Adaptive + persistent** |
| Code execution | Yes (Code Interpreter) | No | No | Yes (sandboxed) |
| Export | Copy only | Copy/share | Copy/notes | PDF + structured export |
| Security model | Opaque | Opaque | Google infra | **Transparent (sandboxed, permission-aware)** |

**Key insight:** No current product combines document Q&A + web search + visible self-improvement + agent transparency. This is the white space MetaAgent occupies.

---

## Sources and Confidence

| Finding | Confidence | Basis |
|---------|------------|-------|
| Table stakes features (TS-1 through TS-22) | HIGH | Direct product usage knowledge through early 2025; these are established patterns across all listed competitors |
| Perplexity citation model | HIGH | Well-documented product pattern, widely discussed |
| ChatGPT Code Interpreter capabilities | HIGH | Well-documented, widely used feature |
| NotebookLM document Q&A model | HIGH | Well-documented Google product |
| Self-evolution as differentiator (D-1 through D-5) | MEDIUM | No competitor offers this visibly; market gap assessment based on product landscape, not user research |
| Agent transparency value (D-6 through D-9) | MEDIUM | Some evidence from Perplexity's success showing sources; full transparency is untested territory |
| Anti-features list | HIGH | Based on observed failures and scope creep patterns in AI product space |
| Competitive positioning | MEDIUM | Based on product states as of early 2025; features may have been added since |

**Live verification recommended for:**
- Current Perplexity Pro features (may have added agent transparency)
- ChatGPT's current memory/personalization capabilities (rapidly evolving)
- NotebookLM's latest features (Google iterates quietly)
- Any new entrants in the AI research assistant space since early 2025
