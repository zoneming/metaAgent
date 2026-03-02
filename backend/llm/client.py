from __future__ import annotations

from typing import Any


class LLMClient:
    def complete_json(
        self,
        prompt: str,
        model: str,
        fallback_models: list[str] | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError


class StaticPipelineLLMClient(LLMClient):
    def complete_json(
        self,
        prompt: str,
        model: str,
        fallback_models: list[str] | None = None,
    ) -> dict[str, Any]:
        if prompt.startswith("Classify user request"):
            return {"task_type": "general", "confidence": 0.99}

        if prompt.startswith("Build an ordered list of execution steps"):
            return {
                "steps": [
                    {
                        "step_id": "step-1",
                        "agent_role": "assistant",
                        "goal": "Respond to the user.",
                        "tool_hints": [],
                    }
                ]
            }

        if prompt.startswith("Repair this JSON"):
            return {
                "steps": [
                    {
                        "step_id": "step-1",
                        "agent_role": "assistant",
                        "goal": "Respond to the user.",
                        "tool_hints": [],
                    }
                ]
            }

        return {"response": "Echo: unable to process prompt"}
