from __future__ import annotations

from typing import Literal, Union

from pydantic import BaseModel, Field, TypeAdapter

PROTOCOL_VERSION = "1.0"


class BaseEnvelope(BaseModel):
    v: str = PROTOCOL_VERSION


class SendMessage(BaseEnvelope):
    type: Literal["send"]
    content: str = Field(min_length=1)
    conversation_id: str | None = None


class CancelMessage(BaseEnvelope):
    type: Literal["cancel"]
    run_id: str


class NewConversationMessage(BaseEnvelope):
    type: Literal["new_conversation"]


ClientMessage = Union[SendMessage, CancelMessage, NewConversationMessage]
CLIENT_MESSAGE_ADAPTER = TypeAdapter(ClientMessage)


class AckEvent(BaseEnvelope):
    type: Literal["ack"] = "ack"
    run_id: str
    conversation_id: str


class ConversationEvent(BaseEnvelope):
    type: Literal["conversation"] = "conversation"
    conversation_id: str


class StepStartedEvent(BaseEnvelope):
    type: Literal["step_started"] = "step_started"
    run_id: str
    conversation_id: str
    step: str


class TokenEvent(BaseEnvelope):
    type: Literal["token"] = "token"
    run_id: str
    conversation_id: str
    token: str


class StepCompletedEvent(BaseEnvelope):
    type: Literal["step_completed"] = "step_completed"
    run_id: str
    conversation_id: str
    step: str


class PlanReadyStep(BaseModel):
    step_id: str
    agent_role: str
    goal: str
    tool_hints: list[str] = Field(default_factory=list)


class PlanReadyEvent(BaseEnvelope):
    type: Literal["plan_ready"] = "plan_ready"
    run_id: str
    conversation_id: str
    steps: list[PlanReadyStep] = Field(default_factory=list)


class PlanStepStatusEvent(BaseEnvelope):
    type: Literal["plan_step_status"] = "plan_step_status"
    run_id: str
    conversation_id: str
    step_id: str
    agent_role: str
    status: Literal["queued", "running", "completed", "failed"]


class EvaluationCompletedEvent(BaseEnvelope):
    type: Literal["evaluation_completed"] = "evaluation_completed"
    run_id: str
    conversation_id: str
    available: bool
    score: float | None = None
    confidence: float | None = None
    band: str
    rationale: str
    subscores: dict[str, float] = Field(default_factory=dict)
    error_code: str | None = None


class StrategyUpdatedField(BaseModel):
    field: str
    before: object | None = None
    after: object | None = None


class StrategyUpdatedEvent(BaseEnvelope):
    type: Literal["strategy_updated"] = "strategy_updated"
    run_id: str
    conversation_id: str
    from_version: int
    to_version: int
    reason: str
    changed_fields: list[StrategyUpdatedField] = Field(default_factory=list)


class DoneEvent(BaseEnvelope):
    type: Literal["done"] = "done"
    run_id: str
    conversation_id: str


class CancelledEvent(BaseEnvelope):
    type: Literal["cancelled"] = "cancelled"
    run_id: str
    conversation_id: str | None = None


class ErrorEvent(BaseEnvelope):
    type: Literal["error"] = "error"
    run_id: str | None = None
    conversation_id: str | None = None
    message: str
    code: str | None = None
    retry_after_sec: int | None = None
    trace_id: str | None = None


class UploadStatusEvent(BaseEnvelope):
    type: Literal["upload_status"] = "upload_status"
    conversation_id: str
    document_id: str
    filename: str
    status: Literal["uploading", "processing", "ready", "failed"]
    message: str | None = None


class DocumentDetachedEvent(BaseEnvelope):
    type: Literal["document_detached"] = "document_detached"
    conversation_id: str
    document_id: str
    filename: str


ServerEvent = Union[
    AckEvent,
    ConversationEvent,
    StepStartedEvent,
    TokenEvent,
    StepCompletedEvent,
    PlanReadyEvent,
    PlanStepStatusEvent,
    EvaluationCompletedEvent,
    StrategyUpdatedEvent,
    DoneEvent,
    CancelledEvent,
    ErrorEvent,
    UploadStatusEvent,
    DocumentDetachedEvent,
]
SERVER_EVENT_ADAPTER = TypeAdapter(ServerEvent)


def parse_client_message(payload: dict) -> ClientMessage:
    return CLIENT_MESSAGE_ADAPTER.validate_python(payload)


def parse_server_event(payload: dict) -> ServerEvent:
    return SERVER_EVENT_ADAPTER.validate_python(payload)


def serialize_server_event(event: ServerEvent) -> dict:
    return SERVER_EVENT_ADAPTER.dump_python(event)
