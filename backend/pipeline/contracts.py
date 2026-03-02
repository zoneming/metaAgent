from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class TaskType(StrEnum):
    RESEARCH = "research"
    IMPLEMENTATION = "implementation"
    ANALYSIS = "analysis"
    OPERATIONS = "operations"
    GENERAL = "general"


class TaskClassification(BaseModel):
    task_type: TaskType
    confidence: float = Field(ge=0.0, le=1.0)


class PlanStep(BaseModel):
    step_id: str = Field(min_length=1)
    agent_role: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    tool_hints: list[str] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    steps: list[PlanStep] = Field(min_length=1)


class StepExecutionResult(BaseModel):
    step_id: str
    agent_role: str
    success: bool
    output: dict | None = None
    error: str | None = None


class ExecutionResult(BaseModel):
    success: bool
    step_results: list[StepExecutionResult] = Field(default_factory=list)
