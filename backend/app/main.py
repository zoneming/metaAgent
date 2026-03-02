from __future__ import annotations

from fastapi import FastAPI

from backend.api.uploads import build_router as build_uploads_router
from backend.api.ws_chat import build_router
from backend.chat.repository import ChatRepository
from backend.chat.service import ChatService
from backend.chat.session_manager import SessionManager
from backend.knowledge.ingest import KnowledgeIngestService
from backend.knowledge.store import InMemoryKnowledgeStore
from backend.llm.client import LLMClient, RetryingLLMClient, StaticPipelineLLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.classifier import TaskClassifier
from backend.pipeline.executor import PipelineExecutor
from backend.pipeline.planner import TaskPlanner
from backend.pipeline.runtime import PipelineRuntime
from backend.tools.router import ToolRouter


def _assistant_agent(**kwargs):
    return {"response": f"Echo: {kwargs['user_request']}"}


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
    )
    classifier = TaskClassifier(llm_client=effective_llm, model_policy=model_policy)
    planner = TaskPlanner(llm_client=effective_llm, model_policy=model_policy)
    executor = PipelineExecutor(
        registry={"assistant": _assistant_agent},
        tool_router=ToolRouter(tool_handlers={}, permissions={}),
        model_policy=model_policy,
    )
    runtime = PipelineRuntime(
        classifier=classifier,
        planner=planner,
        executor=executor,
    )
    app.state.chat_service = ChatService(
        repository=app.state.repository,
        pipeline_runtime=runtime,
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
    return app
