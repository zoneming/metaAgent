from backend.llm.client import LLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.knowledge.web_search import TavilyWebSearchAdapter
from backend.pipeline.executor import PipelineExecutor
from backend.pipeline.classifier import TaskClassifier
from backend.pipeline.contracts import ExecutionPlan, PlanStep, TaskClassification, TaskType
from backend.pipeline.planner import TaskPlanner
from backend.tools.router import ToolRouter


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


def test_planner_repair_attempt_produces_valid_plan():
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
    )
    llm_client = FakeLLMClient(
        responses=[
            {"steps": [{"agent_role": "research"}]},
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
    planner = TaskPlanner(llm_client=llm_client, model_policy=policy)
    classification = TaskClassification(task_type=TaskType.RESEARCH, confidence=0.9)

    plan = planner.plan("Find sources", classification)
    assert len(plan.steps) == 1
    assert llm_client.calls[0]["model"] == "planner-model"
    assert llm_client.calls[1]["model"] == "planner-model"


def test_executor_dispatch_order_and_model_policy_selection():
    calls: list[tuple[str, str | None]] = []

    def research_agent(**kwargs):
        calls.append((kwargs["step"].step_id, kwargs["executor_model"]))
        return {"agent": "research", "step": kwargs["step"].step_id}

    def writer_agent(**kwargs):
        calls.append((kwargs["step"].step_id, kwargs["executor_model"]))
        return {"agent": "writer", "step": kwargs["step"].step_id}

    router = ToolRouter(tool_handlers={}, permissions={})
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
        classifier_fallbacks=["classify-fallback"],
        planner_fallbacks=["planner-fallback"],
        executor_fallbacks=["executor-fallback"],
    )
    executor = PipelineExecutor(
        registry={"research": research_agent, "writer": writer_agent},
        tool_router=router,
        model_policy=policy,
    )
    plan = ExecutionPlan(
        steps=[
            PlanStep(
                step_id="step-1",
                agent_role="research",
                goal="Research topic",
                tool_hints=[],
            ),
            PlanStep(
                step_id="step-2",
                agent_role="writer",
                goal="Write summary",
                tool_hints=[],
            ),
        ]
    )

    result = executor.execute(user_request="summarize", plan=plan)
    assert result.success is True
    assert [entry[0] for entry in calls] == ["step-1", "step-2"]
    assert all(model == "executor-model" for _, model in calls)


def test_planner_auto_adds_web_search_for_recency_intent():
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
    )
    llm_client = FakeLLMClient(
        responses=[
            {
                "steps": [
                    {
                        "step_id": "step-1",
                        "agent_role": "assistant",
                        "goal": "Answer the request",
                        "tool_hints": [],
                    }
                ]
            }
        ]
    )
    planner = TaskPlanner(llm_client=llm_client, model_policy=policy)
    classification = TaskClassification(task_type=TaskType.RESEARCH, confidence=0.9)

    plan = planner.plan("What are the latest AI policy changes this week?", classification)

    assert "web.search" in plan.steps[0].tool_hints


def test_planner_avoids_web_search_for_document_only_queries():
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
    )
    llm_client = FakeLLMClient(
        responses=[
            {
                "steps": [
                    {
                        "step_id": "step-1",
                        "agent_role": "assistant",
                        "goal": "Use uploaded file",
                        "tool_hints": ["web.search"],
                    }
                ]
            }
        ]
    )
    planner = TaskPlanner(llm_client=llm_client, model_policy=policy)
    classification = TaskClassification(task_type=TaskType.RESEARCH, confidence=0.9)

    plan = planner.plan("According to the attached PDF, summarize section two.", classification)

    assert "web.search" not in plan.steps[0].tool_hints


def test_executor_emits_conflict_text_when_doc_and_web_evidence_disagree():
    def hybrid_agent(**_kwargs):
        return {
            "doc_evidence": [{"text": "The launch happened in 2024."}],
            "web_evidence": [{"text": "The launch happened in 2025."}],
        }

    executor = PipelineExecutor(
        registry={"assistant": hybrid_agent},
        tool_router=ToolRouter(tool_handlers={}, permissions={}),
    )
    plan = ExecutionPlan(
        steps=[
            PlanStep(
                step_id="step-1",
                agent_role="assistant",
                goal="Answer",
                tool_hints=[],
            )
        ]
    )

    result = executor.execute(user_request="When did the launch happen?", plan=plan)

    assert result.success is True
    output = result.step_results[0].output or {}
    response = output.get("assistant_response", "")
    assert "conflict" in response.lower()
    assert "doc" in response.lower()
    assert "web" in response.lower()


def test_tavily_adapter_normalizes_results_and_bounds_count():
    adapter = TavilyWebSearchAdapter(api_key="test-key")

    payload = adapter.search(
        query="latest ai regulation updates",
        max_results=2,
        transport=lambda *_args, **_kwargs: {
            "results": [
                {"title": "A", "url": "https://a.example", "content": "first"},
                {"title": "B", "url": "https://b.example", "content": "second"},
                {"title": "C", "url": "https://c.example", "content": "third"},
            ]
        },
    )

    assert payload["ok"] is True
    assert len(payload["results"]) == 2
    assert payload["results"][0] == {
        "title": "A",
        "url": "https://a.example",
        "snippet": "first",
        "source_type": "web",
    }


def test_tavily_adapter_returns_safe_failure_when_key_missing():
    adapter = TavilyWebSearchAdapter(api_key=None)

    payload = adapter.search(query="what happened yesterday?")

    assert payload["ok"] is False
    assert payload["results"] == []
    assert payload["error"]["code"] == "web_search_unavailable"
    assert "unavailable" in payload["error"]["message"].lower()
