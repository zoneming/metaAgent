import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.chat.repository import ChatRepository
from backend.chat.service import ChatService
from backend.llm.client import LLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.knowledge.retrieve import EvidenceRecord, retrieve_document_evidence
from backend.knowledge.web_search import TavilyWebSearchAdapter
from backend.evaluation.critic import CriticEvaluator
from backend.evaluation.contracts import CriticBand, CriticEvaluation
from backend.agents.registry import (
    SANDBOX_EXEC_TOOL,
    build_default_tool_handlers,
    build_default_tool_permissions,
)
from backend.pipeline.runtime import RuntimeStreamEvent
from backend.pipeline.executor import PipelineExecutor
from backend.pipeline.classifier import TaskClassifier
from backend.pipeline.contracts import ExecutionPlan, PlanStep, TaskClassification, TaskType
from backend.pipeline.planner import TaskPlanner
from backend.strategy.contracts import FeedbackSignal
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


class _FakeRuntime:
    def execute_stream(
        self,
        *,
        user_request,
        context_messages=None,
        emit_tokens=True,
        strategy_overrides=None,
    ):
        events = [
            RuntimeStreamEvent(type="step_started", step="classify"),
            RuntimeStreamEvent(type="step_completed", step="classify"),
            RuntimeStreamEvent(type="step_started", step="plan"),
            RuntimeStreamEvent(type="step_completed", step="plan"),
            RuntimeStreamEvent(type="step_started", step="execute"),
            RuntimeStreamEvent(type="step_completed", step="execute"),
        ]
        return events, f"Echo: {user_request}"


class _RecordingCritic:
    def __init__(self, should_raise: bool = False):
        self.should_raise = should_raise
        self.calls = []

    def evaluate(self, *, user_request: str, assistant_response: str) -> CriticEvaluation:
        self.calls.append((user_request, assistant_response))
        if self.should_raise:
            raise RuntimeError("critic unavailable")
        return CriticEvaluation(
            available=True,
            score=0.8,
            confidence=0.8,
            band=CriticBand.ADEQUATE,
            rationale="Adequate response",
            subscores={"overall": 0.8},
        )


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


def test_default_permissions_include_sandbox_for_assistant_and_research():
    permissions = build_default_tool_permissions()

    assert SANDBOX_EXEC_TOOL in permissions["assistant"]
    assert SANDBOX_EXEC_TOOL in permissions["research"]
    assert SANDBOX_EXEC_TOOL not in permissions.get("ops", set())


def test_default_handlers_wire_sandbox_executor_handler():
    class _FakeSandboxExecutor:
        def execute(self, request):
            assert request.expression == "2+2"
            return {
                "ok": True,
                "result": "4",
                "execution_code": "print(2+2)",
                "trace": "traceback",
            }

    handlers = build_default_tool_handlers(sandbox_executor=_FakeSandboxExecutor())
    payload = handlers[SANDBOX_EXEC_TOOL]({"expression": "2+2"}, {"step_id": "step-1"})

    assert payload["ok"] is True
    assert payload["result"] == "4"
    assert "execution_code" not in payload
    assert "trace" not in payload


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


def test_executor_strips_internal_execution_fields_from_output():
    def assistant_agent(**_kwargs):
        return {
            "assistant_response": "Result is 4",
            "sandbox": {
                "ok": True,
                "result": "4",
                "execution_code": "print(4)",
                "trace": "internal trace",
            },
            "internal_command": "docker run ...",
        }

    executor = PipelineExecutor(
        registry={"assistant": assistant_agent},
        tool_router=ToolRouter(tool_handlers={}, permissions={}),
    )
    plan = ExecutionPlan(
        steps=[
            PlanStep(
                step_id="step-1",
                agent_role="assistant",
                goal="Calculate",
                tool_hints=[],
            )
        ]
    )

    result = executor.execute(user_request="2+2", plan=plan)

    assert result.success is True
    output = result.step_results[0].output or {}
    assert output["assistant_response"] == "Result is 4"
    assert "internal_command" not in output
    assert "execution_code" not in output["sandbox"]
    assert "trace" not in output["sandbox"]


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


def test_critic_evaluator_returns_valid_contract_payload():
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
        critic_model="critic-model",
        critic_fallbacks=["critic-fallback"],
    )
    llm_client = FakeLLMClient(
        responses=[
            {
                "score": 0.88,
                "confidence": 0.9,
                "band": "strong",
                "rationale": "Clear answer with grounded reasoning.",
                "subscores": {"accuracy": 0.9, "clarity": 0.86},
            }
        ]
    )
    evaluator = CriticEvaluator(llm_client=llm_client, model_policy=policy)

    result = evaluator.evaluate(
        user_request="Summarize this topic",
        assistant_response="Here is a concise summary.",
    )

    assert isinstance(result, CriticEvaluation)
    assert result.available is True
    assert result.score == 0.88
    assert result.confidence == 0.9
    assert result.band is CriticBand.STRONG
    assert result.subscores["accuracy"] == 0.9
    assert llm_client.calls[0]["model"] == "critic-model"
    assert llm_client.calls[0]["fallback_models"] == ["critic-fallback"]


def test_critic_evaluator_normalizes_invalid_payload_to_unavailable():
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
        critic_model="critic-model",
    )
    llm_client = FakeLLMClient(
        responses=[
            {
                "score": 2.4,
                "confidence": -1,
                "band": "unknown",
                "rationale": "",
                "subscores": "invalid",
            }
        ]
    )
    evaluator = CriticEvaluator(llm_client=llm_client, model_policy=policy)

    result = evaluator.evaluate(
        user_request="Question",
        assistant_response="Answer",
    )

    assert result.available is False
    assert result.error_code == "evaluation_unavailable"
    assert result.score is None
    assert result.band is CriticBand.UNAVAILABLE


def test_policy_exposes_dedicated_critic_model_selection():
    policy = PipelineStageModelPolicy(
        classifier_model="classify-model",
        planner_model="planner-model",
        executor_model="executor-model",
        critic_model="critic-model",
        critic_fallbacks=["critic-fallback"],
    )

    selected = policy.for_critic()
    assert selected.model_key == "critic-model"
    assert selected.fallback_models == ["critic-fallback"]


def test_chat_service_runs_critic_non_fatally_and_preserves_done_lifecycle():
    with TemporaryDirectory() as temp_dir:
        db_path = str(Path(temp_dir) / "chat.db")
        repository = ChatRepository(db_path=db_path)
        conversation_id = repository.create_conversation()
        repository.append_message(conversation_id, "user", "hello", "run-user")

        critic = _RecordingCritic()
        service = ChatService(
            repository=repository,
            pipeline_runtime=_FakeRuntime(),
            critic_evaluator=critic,
        )

        emitted = []

        async def emit(event):
            emitted.append(event)

        result = asyncio.run(
            service.run_message(
                run_id="run-1",
                conversation_id=conversation_id,
                content="hello",
                emit=emit,
            )
        )

        assert result == "Echo: hello"
        assert len(critic.calls) == 1
        assert emitted[-1].type == "done"


def test_chat_service_continues_when_critic_raises():
    with TemporaryDirectory() as temp_dir:
        db_path = str(Path(temp_dir) / "chat.db")
        repository = ChatRepository(db_path=db_path)
        conversation_id = repository.create_conversation()
        repository.append_message(conversation_id, "user", "hello", "run-user")

        service = ChatService(
            repository=repository,
            pipeline_runtime=_FakeRuntime(),
            critic_evaluator=_RecordingCritic(should_raise=True),
        )

        emitted = []

        async def emit(event):
            emitted.append(event)

        result = asyncio.run(
            service.run_message(
                run_id="run-2",
                conversation_id=conversation_id,
                content="hello",
                emit=emit,
            )
        )

        assert result == "Echo: hello"
        assert emitted[-1].type == "done"


def test_strategy_override_is_projected_into_planner_prompt():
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
                        "goal": "answer",
                        "tool_hints": [],
                    }
                ]
            }
        ]
    )
    planner = TaskPlanner(llm_client=llm_client, model_policy=policy)
    classification = TaskClassification(task_type=TaskType.RESEARCH, confidence=0.9)

    _ = planner.plan(
        "Need a grounded answer",
        classification,
        retrieval_depth_override=5,
        verification_level_override="strict",
    )

    prompt = llm_client.calls[0]["prompt"].lower()
    assert "retrieval depth: 5" in prompt
    assert "verification level: strict" in prompt


def test_strategy_fallback_passes_empty_runtime_overrides_when_snapshot_missing():
    class _CaptureRuntime:
        def __init__(self):
            self.calls = []
            self.model_policy = PipelineStageModelPolicy(
                classifier_model="classify-model",
                planner_model="planner-model",
                executor_model="executor-model",
            )

        def execute_stream(
            self,
            *,
            user_request,
            context_messages=None,
            emit_tokens=True,
            strategy_overrides,
        ):
            self.calls.append(strategy_overrides)
            return [], "Echo: hi"

    with TemporaryDirectory() as temp_dir:
        db_path = str(Path(temp_dir) / "chat.db")
        repository = ChatRepository(db_path=db_path)
        conversation_id = repository.create_conversation("conv-a")
        repository.append_message(conversation_id, "user", "hi", "run-user")
        runtime = _CaptureRuntime()
        service = ChatService(
            repository=repository,
            pipeline_runtime=runtime,
            critic_evaluator=_RecordingCritic(),
        )

        emitted = []

        async def emit(event):
            emitted.append(event)

        result = asyncio.run(
            service.run_message(
                run_id="run-strategy-fallback",
                conversation_id=conversation_id,
                content="hi",
                emit=emit,
            )
        )

        assert result == "Echo: hi"
        assert len(runtime.calls) == 1
        overrides = runtime.calls[0]
        assert overrides.strategy_version is None
        assert overrides.retrieval_depth is None
        assert overrides.verification_level is None


def test_no_feedback_baseline_planner_prompt_omits_feedback_clause():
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
                        "goal": "answer",
                        "tool_hints": [],
                    }
                ]
            }
        ]
    )
    planner = TaskPlanner(llm_client=llm_client, model_policy=policy)
    classification = TaskClassification(task_type=TaskType.GENERAL, confidence=0.9)

    _ = planner.plan("Give me a summary of this topic.", classification)

    prompt = llm_client.calls[0]["prompt"]
    assert "Feedback signal --" not in prompt


def test_feedback_influence_planner_prompt_includes_feedback_clause():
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
                        "goal": "answer",
                        "tool_hints": [],
                    }
                ]
            }
        ]
    )
    planner = TaskPlanner(llm_client=llm_client, model_policy=policy)
    classification = TaskClassification(task_type=TaskType.GENERAL, confidence=0.9)

    _ = planner.plan(
        "Give me a summary of this topic.",
        classification,
        feedback_signal_override=FeedbackSignal(
            strictness_shift=1,
            source_penalties={"domain:example.com": 0.4},
            negative_count=2,
            positive_count=0,
        ),
    )

    prompt = llm_client.calls[0]["prompt"]
    assert "Feedback signal --" in prompt
    assert "scoped source penalties: 1" in prompt


def test_source_unreliable_penalty_demotes_external_evidence():
    class _NoDocsIngest:
        def list_retrieval_chunks(self, _conversation_id):
            return []

    evidence = [
        EvidenceRecord(
            source_type="web",
            source_label="Old unreliable source",
            source_url="https://bad.example.com/post",
            confidence=0.9,
            chunk_id="web-1",
            document_id="web-1",
            text="policy update from last year",
            page_start=1,
            page_end=1,
        ),
        EvidenceRecord(
            source_type="web",
            source_label="Trusted source",
            source_url="https://good.example.com/post",
            confidence=0.7,
            chunk_id="web-2",
            document_id="web-2",
            text="policy update from this year",
            page_start=1,
            page_end=1,
        ),
    ]

    ranked = retrieve_document_evidence(
        conversation_id="conv-1",
        query_text="policy update",
        ingest_service=_NoDocsIngest(),
        max_results=2,
        external_evidence=evidence,
        source_penalties={"domain:bad.example.com": 0.6},
    )

    assert len(ranked) == 2
    assert ranked[0].source_url == "https://good.example.com/post"
    assert ranked[1].source_url == "https://bad.example.com/post"
