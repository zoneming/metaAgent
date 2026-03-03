from __future__ import annotations

from collections.abc import Callable
from typing import Any

from backend.knowledge.web_search import TavilyWebSearchAdapter
from backend.sandbox.contracts import SandboxExecutionRequest
from backend.sandbox.executor import DockerSandboxExecutor
from backend.sandbox.sanitizer import sanitize_execution_payload

class UnknownAgentRoleError(Exception):
    pass


AgentHandler = Callable[..., dict[str, Any]]

WEB_SEARCH_TOOL = "web.search"
SANDBOX_EXEC_TOOL = "sandbox.exec"


def build_default_tool_permissions() -> dict[str, set[str]]:
    return {
        "assistant": {WEB_SEARCH_TOOL, SANDBOX_EXEC_TOOL},
        "research": {WEB_SEARCH_TOOL, SANDBOX_EXEC_TOOL},
    }


def build_default_tool_handlers(
    *,
    web_search: TavilyWebSearchAdapter | None = None,
    sandbox_executor: DockerSandboxExecutor | None = None,
) -> dict[str, Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]]:
    handlers: dict[str, Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]] = {}
    if web_search is None:
        pass
    else:
        def invoke_web_search(args: dict[str, Any], _context: dict[str, Any]) -> dict[str, Any]:
            max_results = args.get("max_results")
            resolved_max: int | None = None
            if isinstance(max_results, int):
                resolved_max = max_results
            elif isinstance(max_results, str) and max_results.strip():
                try:
                    resolved_max = int(max_results.strip())
                except ValueError:
                    resolved_max = None
            return web_search.search(
                query=str(args.get("query", "")),
                max_results=resolved_max,
            )

        handlers[WEB_SEARCH_TOOL] = invoke_web_search

    if sandbox_executor is not None:
        def invoke_sandbox_exec(args: dict[str, Any], _context: dict[str, Any]) -> dict[str, Any]:
            expression = str(args.get("expression", "")).strip()
            payload = sandbox_executor.execute(
                SandboxExecutionRequest(expression=expression),
            )
            return sanitize_execution_payload(payload)

        handlers[SANDBOX_EXEC_TOOL] = invoke_sandbox_exec

    return handlers


class AgentRegistry:
    def __init__(self, handlers: dict[str, AgentHandler]) -> None:
        self._handlers = dict(handlers)

    def resolve(self, role: str) -> AgentHandler:
        handler = self._handlers.get(role)
        if handler is None:
            raise UnknownAgentRoleError(f"No agent handler registered for role '{role}'.")
        return handler
