from backend.llm.client import LLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.executor import PipelineExecutor
from backend.pipeline.classifier import TaskClassifier
from backend.pipeline.contracts import ExecutionPlan, PlanStep, TaskType
from backend.pipeline.planner import TaskPlanner
from backend.tools.router import PermissionDeniedError, ToolRouter


class FakeLLMClient(LLMClient):
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def complete_json(self, prompt, model, fallback_models=None):
        self.calls.append(
            {
                "prompt": prompt,
                "model": model,
                "fallback_models": list(fallback_models or []),
            }
        )
        if not self.responses:
            raise AssertionError("No fake response available")
        return self.responses.pop(0)


def test_classifier_and_planner_contracts():
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
        classifier_fallbacks=["classify-fallback"],
        planner_fallbacks=["planner-fallback"],
        executor_fallbacks=["executor-fallback"],
    )
    llm_client = FakeLLMClient(
        responses=[
            {"task_type": "research", "confidence": 0.92},
            {
                "steps": [
                    {
                        "step_id": "step-1",
                        "agent_role": "research",
                        "goal": "Collect sources",
                        "tool_hints": ["web.search"],
                    }
                ]
            },
        ]
    )

    classifier = TaskClassifier(llm_client=llm_client, model_policy=policy)
    classification = classifier.classify("Find latest AI regulation updates")
    assert classification.task_type is TaskType.RESEARCH
    assert classification.confidence > 0.0

    planner = TaskPlanner(llm_client=llm_client, model_policy=policy)
    plan = planner.plan("Find latest AI regulation updates", classification)
    assert len(plan.steps) == 1
    step = plan.steps[0]
    assert isinstance(step, PlanStep)
    assert step.step_id == "step-1"
    assert step.agent_role == "research"
    assert step.goal
    assert step.tool_hints == ["web.search"]

    assert llm_client.calls[0]["model"] == policy.for_classifier().model_key
    assert llm_client.calls[1]["model"] == policy.for_planner().model_key


def test_tool_router_blocks_unauthorized_tool():
    def fake_search(args, context):
        return {"ok": True, "args": args, "step": context["step_id"]}

    def ops_agent(**kwargs):
        tools = kwargs["tools"]
        step = kwargs["step"]
        return tools.invoke(step.tool_hints[0], {"query": "ping"})

    router = ToolRouter(
        tool_handlers={"web.search": fake_search},
        permissions={"research": {"web.search"}},
    )
    executor = PipelineExecutor(
        registry={"ops": ops_agent},
        tool_router=router,
    )
    plan = ExecutionPlan(
        steps=[
            PlanStep(
                step_id="step-unauthorized",
                agent_role="ops",
                goal="Try tool without permission",
                tool_hints=["web.search"],
            )
        ]
    )

    result = executor.execute(
        user_request="ping",
        plan=plan,
    )

    assert result.success is False
    assert len(result.step_results) == 1
    failed_step = result.step_results[0]
    assert failed_step.step_id == "step-unauthorized"
    assert failed_step.error
    assert "not permitted" in failed_step.error.lower()
