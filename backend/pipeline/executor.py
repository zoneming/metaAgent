from __future__ import annotations

from collections.abc import Callable
from typing import Any

from backend.agents.registry import AgentRegistry, UnknownAgentRoleError
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.contracts import ExecutionPlan, ExecutionResult, StepExecutionResult
from backend.tools.router import PermissionDeniedError, ToolRouter, UnknownToolError


class StepToolInvoker:
    def __init__(self, tool_router: ToolRouter, agent_role: str, step_id: str) -> None:
        self._tool_router = tool_router
        self._agent_role = agent_role
        self._step_id = step_id

    def invoke(self, tool_name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._tool_router.invoke(
            agent_role=self._agent_role,
            tool_name=tool_name,
            args=args,
            step_id=self._step_id,
        )


class PipelineExecutor:
    def __init__(
        self,
        registry: AgentRegistry | dict[str, Callable[..., dict[str, Any]]],
        tool_router: ToolRouter,
        model_policy: PipelineStageModelPolicy | None = None,
    ) -> None:
        if isinstance(registry, AgentRegistry):
            self._registry = registry
        else:
            self._registry = AgentRegistry(registry)
        self._tool_router = tool_router
        self._model_policy = model_policy

    def execute(self, user_request: str, plan: ExecutionPlan) -> ExecutionResult:
        step_results: list[StepExecutionResult] = []
        executor_model = self._model_policy.for_executor().model_key if self._model_policy else None

        for step in plan.steps:
            try:
                handler = self._registry.resolve(step.agent_role)
                tools = StepToolInvoker(
                    tool_router=self._tool_router,
                    agent_role=step.agent_role,
                    step_id=step.step_id,
                )
                output = handler(
                    step=step,
                    user_request=user_request,
                    tools=tools,
                    executor_model=executor_model,
                )
                step_results.append(
                    StepExecutionResult(
                        step_id=step.step_id,
                        agent_role=step.agent_role,
                        success=True,
                        output=output,
                    )
                )
            except (PermissionDeniedError, UnknownToolError, UnknownAgentRoleError) as exc:
                step_results.append(
                    StepExecutionResult(
                        step_id=step.step_id,
                        agent_role=step.agent_role,
                        success=False,
                        error=str(exc),
                    )
                )
                return ExecutionResult(success=False, step_results=step_results)

        return ExecutionResult(success=True, step_results=step_results)
