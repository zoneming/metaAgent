# Repository Guidelines

## Project Structure & Module Organization
- `backend/`: main Python application code (chat pipeline, API routers, tools, strategy, knowledge, reports).
- `backend/tests/`: backend test suite (`test_*.py`) covering API, websocket flow, sandboxing, and strategy behavior.
- `frontend/`: TypeScript/React client code and frontend tests.
- `frontend/src/chat/`, `frontend/src/protocol/`, `frontend/src/markdown/`: primary UI and transport modules.
- `fastapi/`: local lightweight FastAPI test doubles used by backend tests.
- `.planning/`: planning artifacts; treat as process docs, not runtime code.

## Build, Test, and Development Commands
- `cd frontend && npm install`: install frontend dependencies.
- `cd frontend && npm test`: run Vitest suite (`jsdom` environment).
- `python -m unittest discover -s backend/tests -p "test_*.py"`: run backend tests.
- `python -m pytest backend/tests` (optional): alternative backend runner if `pytest` is installed.

## Coding Style & Naming Conventions
- Python: 4-space indentation, type hints preferred, module-level `snake_case`, class names `PascalCase`.
- TypeScript/React: functional components, `PascalCase` component files (`ChatApp.tsx`), helpers/hooks in `camelCase` (`useChatSession.ts`).
- Keep imports explicit and grouped by stdlib/third-party/local where practical.
- Follow existing quote/formatting style in each area (frontend currently uses double quotes).

## Testing Guidelines
- Backend tests live in `backend/tests/` and should be named `test_<feature>.py`.
- Frontend tests live beside features or in `__tests__`, named `*.test.ts` / `*.test.tsx`.
- Prefer deterministic tests (`:memory:` DB, temporary directories, fixed fixtures) over external dependencies.
- Add or update tests for any behavior change in API contracts, websocket events, or chat state flows.

## Commit & Pull Request Guidelines
- Use conventional commit types seen in history: `feat(...)`, `test(...)`, `docs(...)`.
- Include a scoped identifier when relevant (example: `feat(05-03): add export action`).
- Keep commits focused and atomic; avoid mixing refactors with behavior changes.
- PRs should include:
  - clear summary of behavior changes,
  - linked issue/phase reference,
  - test evidence (`npm test`, backend test command output),
  - UI screenshots/GIFs when frontend behavior changes.

## Security & Configuration Tips
- Do not commit secrets. Set runtime credentials (for example `TAVILY_API_KEY`) via environment variables.
- Keep sandbox/tool permission behavior explicit when modifying `backend/tools/` or execution paths.
