# metaAgent

A full-stack meta-agent chat application with a Python backend and a TypeScript/React frontend.

## Project Layout

- `backend/` - core chat pipeline, API routes, tools, strategy, and tests
- `frontend/` - React client, chat UI, websocket protocol, and Vitest tests
- `fastapi/` - local FastAPI test doubles used in backend testing
- `.planning/` - planning and execution artifacts

## Prerequisites

- Python 3.11+ (3.13 is also used in this repo)
- Node.js 20+
- npm

## Quick Start

1. Install frontend dependencies:

```bash
cd frontend
npm install
```

2. Run frontend tests:

```bash
npm test
```

3. Run backend tests from repo root:

```bash
python -m unittest discover -s backend/tests -p "test_*.py"
```

## Environment Variables

- `TAVILY_API_KEY` (optional): enables web search integration in backend execution flow.

Example:

```bash
export TAVILY_API_KEY="your_api_key"
```

## Development Notes

- Frontend tests use Vitest with `jsdom`.
- Backend tests are written with `unittest` and use isolated temp resources (`:memory:` DB or temp dirs) when possible.
- Keep commit messages scoped and consistent (e.g., `feat(05-03): ...`, `test(05-03): ...`, `docs(...): ...`).
