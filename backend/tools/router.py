from __future__ import annotations

from collections.abc import Callable
from typing import Any


class PermissionDeniedError(Exception):
    pass


class UnknownToolError(Exception):
    pass


class ToolRouter:
    def __init__(
        self,
        tool_handlers: dict[str, Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]],
        permissions: dict[str, set[str]],
    ) -> None:
        self._tool_handlers = dict(tool_handlers)
        self._permissions = {role: set(allowed) for role, allowed in permissions.items()}
        self._audit_log: list[dict[str, Any]] = []

    @property
    def audit_log(self) -> list[dict[str, Any]]:
        return list(self._audit_log)

    def is_permitted(self, *, agent_role: str, tool_name: str) -> bool:
        allowed = self._permissions.get(agent_role)
        return bool(allowed and tool_name in allowed)

    def invoke(
        self,
        *,
        agent_role: str,
        tool_name: str,
        args: dict[str, Any] | None,
        step_id: str,
    ) -> dict[str, Any]:
        if not self.is_permitted(agent_role=agent_role, tool_name=tool_name):
            self._audit_log.append(
                {
                    "step_id": step_id,
                    "agent_role": agent_role,
                    "tool_name": tool_name,
                    "allowed": False,
                }
            )
            raise PermissionDeniedError(
                f"Tool '{tool_name}' is not permitted for agent role '{agent_role}'."
            )

        handler = self._tool_handlers.get(tool_name)
        if handler is None:
            self._audit_log.append(
                {
                    "step_id": step_id,
                    "agent_role": agent_role,
                    "tool_name": tool_name,
                    "allowed": True,
                    "missing_handler": True,
                }
            )
            raise UnknownToolError(f"No handler found for tool '{tool_name}'.")

        context = {"step_id": step_id, "agent_role": agent_role}
        output = handler(args or {}, context)
        self._audit_log.append(
            {
                "step_id": step_id,
                "agent_role": agent_role,
                "tool_name": tool_name,
                "allowed": True,
            }
        )
        return output
