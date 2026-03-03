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

    def execute(
        self,
        user_request: str,
        plan: ExecutionPlan,
        on_step_status: Callable[[str, str, str], None] | None = None,
        model_policy_override: PipelineStageModelPolicy | None = None,
    ) -> ExecutionResult:
        step_results: list[StepExecutionResult] = []
        active_policy = model_policy_override or self._model_policy
        executor_model = active_policy.for_executor().model_key if active_policy else None

        for step in plan.steps:
            if on_step_status is not None:
                on_step_status(step.step_id, step.agent_role, "running")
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
                output = self._strip_internal_execution_fields(output)
                output = self._enforce_hybrid_conflict_policy(output)
                step_results.append(
                    StepExecutionResult(
                        step_id=step.step_id,
                        agent_role=step.agent_role,
                        success=True,
                        output=output,
                    )
                )
                if on_step_status is not None:
                    on_step_status(step.step_id, step.agent_role, "completed")
            except (PermissionDeniedError, UnknownToolError, UnknownAgentRoleError) as exc:
                step_results.append(
                    StepExecutionResult(
                        step_id=step.step_id,
                        agent_role=step.agent_role,
                        success=False,
                        error=str(exc),
                    )
                )
                if on_step_status is not None:
                    on_step_status(step.step_id, step.agent_role, "failed")
                return ExecutionResult(success=False, step_results=step_results)

        return ExecutionResult(success=True, step_results=step_results)

    @staticmethod
    def _enforce_hybrid_conflict_policy(output: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(output, dict):
            return output

        doc_evidence = output.get("doc_evidence")
        web_evidence = output.get("web_evidence")
        if not isinstance(doc_evidence, list) or not isinstance(web_evidence, list):
            return output
        if not doc_evidence or not web_evidence:
            return output

        doc_claim = str(doc_evidence[0].get("text", "")).strip() if isinstance(doc_evidence[0], dict) else ""
        web_claim = str(web_evidence[0].get("text", "")).strip() if isinstance(web_evidence[0], dict) else ""
        if not doc_claim or not web_claim:
            return output
        if doc_claim.lower() == web_claim.lower():
            return output

        output = dict(output)
        output["assistant_response"] = (
            "Conflict detected between document and web evidence. "
            f"Document evidence says: {doc_claim} "
            f"Web evidence says: {web_claim}"
        )
        return output

    @staticmethod
    def _strip_internal_execution_fields(output: dict[str, Any]) -> dict[str, Any]:
        forbidden = {
            "execution_code",
            "internal_command",
            "trace",
            "stdout",
            "stderr",
            "raw_container_output",
            "container_id",
        }

        def sanitize(value: Any) -> Any:
            if isinstance(value, dict):
                return {
                    key: sanitize(current)
                    for key, current in value.items()
                    if key not in forbidden
                }
            if isinstance(value, list):
                return [sanitize(item) for item in value]
            return value

        return sanitize(output)
