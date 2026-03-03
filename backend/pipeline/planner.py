from __future__ import annotations

import re

from pydantic import ValidationError

from backend.llm.client import LLMClient
from backend.llm.model_policy import PipelineStageModelPolicy
from backend.pipeline.contracts import ExecutionPlan, TaskClassification
from backend.strategy.contracts import FeedbackSignal


class TaskPlanner:
    def __init__(self, llm_client: LLMClient, model_policy: PipelineStageModelPolicy) -> None:
        self._llm_client = llm_client
        self._model_policy = model_policy

    def plan(
        self,
        user_request: str,
        classification: TaskClassification,
        model_policy_override: PipelineStageModelPolicy | None = None,
        retrieval_depth_override: int | None = None,
        verification_level_override: str | None = None,
        feedback_signal_override: FeedbackSignal | None = None,
    ) -> ExecutionPlan:
        active_policy = model_policy_override or self._model_policy
        selected_model = active_policy.for_planner()
        strategy_clause = ""
        if retrieval_depth_override is not None and verification_level_override is not None:
            strategy_clause = (
                f" Strategy override -- retrieval depth: {retrieval_depth_override}. "
                f"Verification level: {verification_level_override}."
            )
        if feedback_signal_override is not None:
            source_penalty_count = len(feedback_signal_override.source_penalties)
            strategy_clause += (
                " Feedback signal -- "
                f"strictness shift: {feedback_signal_override.strictness_shift}; "
                f"negative count: {feedback_signal_override.negative_count}; "
                f"positive count: {feedback_signal_override.positive_count}; "
                f"scoped source penalties: {source_penalty_count}."
            )
        response = self._llm_client.complete_json(
            prompt=(
                "Build an ordered list of execution steps with fields: step_id, "
                "agent_role, goal, tool_hints. "
                f"Task type: {classification.task_type}. Request: {user_request}."
                f"{strategy_clause}"
            ),
            model=selected_model.model_key,
            fallback_models=selected_model.fallback_models,
        )

        try:
            plan = ExecutionPlan.model_validate(response)
        except ValidationError:
            repair_response = self._llm_client.complete_json(
                prompt=(
                    "Repair this JSON into schema {steps:[{step_id,agent_role,goal,tool_hints}]}. "
                    f"JSON: {response}"
                ),
                model=selected_model.model_key,
                fallback_models=selected_model.fallback_models,
            )
            try:
                plan = ExecutionPlan.model_validate(repair_response)
            except ValidationError as exc:
                raise ValueError(
                    "Unable to build a valid execution plan. Please try again."
                ) from exc
        return self._apply_search_policy(plan, user_request, feedback_signal_override)

    def _apply_search_policy(
        self,
        plan: ExecutionPlan,
        user_request: str,
        feedback_signal: FeedbackSignal | None = None,
    ) -> ExecutionPlan:
        needs_web = _has_recency_or_external_intent(user_request)
        doc_only = _is_document_only_request(user_request)

        for step in plan.steps:
            deduped_hints = list(dict.fromkeys(step.tool_hints))
            if doc_only:
                step.tool_hints = [hint for hint in deduped_hints if hint != "web.search"]
                continue
            if needs_web and "web.search" not in deduped_hints:
                step.tool_hints = [*deduped_hints, "web.search"]
                needs_web = False
                continue
            step.tool_hints = deduped_hints
        return plan


_RECENCY_OR_EXTERNAL_PATTERNS = (
    r"\blatest\b",
    r"\bcurrent\b",
    r"\brecent\b",
    r"\btoday\b",
    r"\bthis week\b",
    r"\byesterday\b",
    r"\bnews\b",
    r"\bonline\b",
    r"\bweb\b",
    r"\binternet\b",
    r"\boutside\b",
    r"\bexternal\b",
)

_DOCUMENT_ONLY_PATTERNS = (
    r"\battached\b",
    r"\buploaded\b",
    r"\bthis pdf\b",
    r"\bthe pdf\b",
    r"\bthe document\b",
    r"\baccording to\b",
    r"\bfrom my file\b",
)


def _has_recency_or_external_intent(user_request: str) -> bool:
    lowered = user_request.lower()
    return any(re.search(pattern, lowered) for pattern in _RECENCY_OR_EXTERNAL_PATTERNS)


def _is_document_only_request(user_request: str) -> bool:
    lowered = user_request.lower()
    has_doc_reference = any(re.search(pattern, lowered) for pattern in _DOCUMENT_ONLY_PATTERNS)
    return has_doc_reference and not _has_recency_or_external_intent(user_request)
