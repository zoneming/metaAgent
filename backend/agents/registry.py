from __future__ import annotations

from collections.abc import Callable
from typing import Any


class UnknownAgentRoleError(Exception):
    pass


AgentHandler = Callable[..., dict[str, Any]]


class AgentRegistry:
    def __init__(self, handlers: dict[str, AgentHandler]) -> None:
        self._handlers = dict(handlers)

    def resolve(self, role: str) -> AgentHandler:
        handler = self._handlers.get(role)
        if handler is None:
            raise UnknownAgentRoleError(f"No agent handler registered for role '{role}'.")
        return handler
