from __future__ import annotations

import os
import re

from fastapi import FastAPI

from backend.agents.registry import build_default_tool_handlers, build_default_tool_permissions
from backend.api.feedback import build_router as build_feedback_router
from backend.api.exports import build_router as build_exports_router
from backend.api.uploads import build_router as build_uploads_router
from backend.api.ws_chat import build_router
from backend.chat.repository import ChatRepository
from backend.chat.service import ChatService
from backend.chat.session_manager import SessionManager
from backend.evaluation.critic import CriticEvaluator
from backend.knowledge.citations import format_answer_with_citations
from backend.knowledge.ingest import KnowledgeIngestService
from backend.knowledge.retrieve import EvidenceRecord, retrieve_document_evidence
from backend.knowledge.store import InMemoryKnowledgeStore
from backend.knowledge.web_search import TavilyWebSearchAdapter
from backend.llm.client import LLMClient, RetryingLLMClient, StaticPipelineLLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.classifier import TaskClassifier
from backend.pipeline.executor import PipelineExecutor
from backend.pipeline.planner import TaskPlanner
from backend.pipeline.runtime import PipelineRuntime
from backend.sandbox.executor import DockerSandboxExecutor
from backend.strategy.manager import StrategyManager
from backend.tools.router import ToolRouter


def _assistant_agent(**kwargs):
    response = f"Echo: {kwargs['user_request']}"
    step = kwargs["step"]
    tools = kwargs["tools"]
    web_evidence: list[dict[str, str]] = []

    if "web.search" in step.tool_hints:
        payload = tools.invoke("web.search", {"query": kwargs["user_request"]})
        if payload.get("ok"):
            web_evidence = list(payload.get("results", []))
            if web_evidence:
                response = (
                    "Using web evidence for a recency/external request. "
                    f"{response}"
                )
    if "sandbox.exec" in step.tool_hints:
        sandbox_payload = tools.invoke(
            "sandbox.exec",
            {"expression": kwargs["user_request"]},
        )
        if sandbox_payload.get("ok"):
            response = f"Calculation result: {sandbox_payload.get('result', '')}"
        else:
            error = sandbox_payload.get("error") or {}
            response = str(error.get("message", "Sandbox execution failed."))

    return {
        "response": response,
        "web_evidence": [
            {"text": item.get("snippet") or item.get("title", "")}
            for item in web_evidence
        ],
    }


_EXTERNAL_PATTERNS = (
    r"\blatest\b",
    r"\brecent\b",
    r"\bcurrent\b",
    r"\btoday\b",
    r"\bnews\b",
    r"\bexternal\b",
    r"\bweb\b",
    r"\binternet\b",
)


def _needs_web_search(user_request: str) -> bool:
    lowered = user_request.lower()
    return any(re.search(pattern, lowered) for pattern in _EXTERNAL_PATTERNS)


def _build_hybrid_evidence_resolver(
    *,
    ingest_service: KnowledgeIngestService,
    web_search: TavilyWebSearchAdapter,
    strategy_manager: StrategyManager,
):
    def resolve(*, conversation_id: str, user_request: str) -> list[EvidenceRecord]:
        feedback_signal = strategy_manager.build_feedback_signal(conversation_id=conversation_id)
        web_evidence: list[EvidenceRecord] = []
        if _needs_web_search(user_request):
            payload = web_search.search(query=user_request, max_results=3)
            if payload.get("ok"):
                for index, item in enumerate(payload.get("results", []), start=1):
                    web_evidence.append(
                        EvidenceRecord(
                            source_type="web",
                            source_label=str(item.get("title", "Web result")).strip() or "Web result",
                            source_url=str(item.get("url", "")).strip() or None,
                            confidence=0.6,
                            chunk_id=f"web-{index}",
                            document_id=f"web-{index}",
                            text=str(item.get("snippet", "")).strip()
                            or str(item.get("title", "")).strip(),
                            page_start=1,
                            page_end=1,
                            reachable=True,
                        )
                    )

        return retrieve_document_evidence(
            conversation_id=conversation_id,
            query_text=user_request,
            ingest_service=ingest_service,
            max_results=6,
            external_evidence=web_evidence,
            source_penalties=feedback_signal.source_penalties,
        )

    return resolve


def _build_hybrid_citation_formatter():
    def format_hybrid(answer_text: str, evidence: list[EvidenceRecord]) -> str:
        doc_evidence = [entry for entry in evidence if entry.source_type == "doc"]
        web_evidence = [entry for entry in evidence if entry.source_type == "web"]

        attribution_lines: list[str] = []
        if doc_evidence:
            attribution_lines.append("Document evidence used (doc).")
        if web_evidence:
            attribution_lines.append("Web evidence used (web).")
        if doc_evidence and web_evidence:
            doc_claim = doc_evidence[0].text.strip()
            web_claim = web_evidence[0].text.strip()
            if doc_claim and web_claim and doc_claim.lower() != web_claim.lower():
                attribution_lines.append(
                    f"Conflict: document says '{doc_claim}' while web says '{web_claim}'."
                )

        if attribution_lines:
            answer_text = " ".join(attribution_lines) + " " + answer_text
        return format_answer_with_citations(answer_text, evidence)

    return format_hybrid


def create_app(db_path: str = ":memory:", llm_client: LLMClient | None = None) -> FastAPI:
    app = FastAPI()
    app.state.db_path = db_path
    app.state.session_manager = SessionManager()
    app.state.repository = ChatRepository(db_path=db_path)
    app.state.knowledge_store = InMemoryKnowledgeStore()
    app.state.knowledge_ingest = KnowledgeIngestService(
        repository=app.state.repository,
        store=app.state.knowledge_store,
    )

    effective_llm = llm_client or RetryingLLMClient(transport=StaticPipelineLLMClient())
    model_policy = PipelineStageModelPolicy(
        classifier_model="classifier-model",
        planner_model="planner-model",
        executor_model="executor-model",
        critic_model="critic-model",
    )
    classifier = TaskClassifier(llm_client=effective_llm, model_policy=model_policy)
    planner = TaskPlanner(llm_client=effective_llm, model_policy=model_policy)
    web_search = TavilyWebSearchAdapter(api_key=os.getenv("TAVILY_API_KEY"))
    sandbox_executor = DockerSandboxExecutor()
    executor = PipelineExecutor(
        registry={"assistant": _assistant_agent},
        tool_router=ToolRouter(
            tool_handlers=build_default_tool_handlers(
                web_search=web_search,
                sandbox_executor=sandbox_executor,
            ),
            permissions=build_default_tool_permissions(),
        ),
        model_policy=model_policy,
    )
    runtime = PipelineRuntime(
        classifier=classifier,
        planner=planner,
        executor=executor,
        model_policy=model_policy,
    )
    critic_evaluator = CriticEvaluator(
        llm_client=effective_llm,
        model_policy=model_policy,
    )
    strategy_manager = StrategyManager(repository=app.state.repository)
    app.state.chat_service = ChatService(
        repository=app.state.repository,
        pipeline_runtime=runtime,
        evidence_resolver=_build_hybrid_evidence_resolver(
            ingest_service=app.state.knowledge_ingest,
            web_search=web_search,
            strategy_manager=strategy_manager,
        ),
        citation_formatter=_build_hybrid_citation_formatter(),
        critic_evaluator=critic_evaluator,
        strategy_manager=strategy_manager,
    )

    app.include_router(
        build_router(
            app.state.session_manager,
            app.state.repository,
            app.state.chat_service,
        )
    )
    app.include_router(
        build_uploads_router(
            app.state.session_manager,
            app.state.repository,
            app.state.knowledge_ingest,
        )
    )
    app.include_router(build_feedback_router(app.state.repository))
    app.include_router(build_exports_router(app.state.repository))
    return app
