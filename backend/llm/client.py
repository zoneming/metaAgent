from __future__ import annotations

import random
import time
from typing import Any, Callable


class LLMClient:
    def complete_json(
        self,
        prompt: str,
        model: str,
        fallback_models: list[str] | None = None,
    ) -> dict[str, Any]:
        raise NotImplementedError


class TransientLLMError(Exception):
    pass


class RateLimitLLMError(Exception):
    def __init__(self, message: str, retry_after_sec: int | None = None) -> None:
        super().__init__(message)
        self.retry_after_sec = retry_after_sec


class RetryingLLMClient(LLMClient):
    def __init__(
        self,
        transport: LLMClient,
        max_attempts: int = 3,
        base_delay_seconds: float = 0.2,
        max_delay_seconds: float = 2.0,
        jitter_factor: float = 0.2,
        sleep: Callable[[float], None] | None = None,
        random_fn: Callable[[], float] | None = None,
    ) -> None:
        self._transport = transport
        self._max_attempts = max(1, max_attempts)
        self._base_delay_seconds = max(0.0, base_delay_seconds)
        self._max_delay_seconds = max(0.0, max_delay_seconds)
        self._jitter_factor = max(0.0, jitter_factor)
        self._sleep = sleep or time.sleep
        self._random = random_fn or random.random

    def complete_json(
        self,
        prompt: str,
        model: str,
        fallback_models: list[str] | None = None,
    ) -> dict[str, Any]:
        for attempt in range(1, self._max_attempts + 1):
            try:
                return self._transport.complete_json(prompt, model, fallback_models)
            except RateLimitLLMError:
                raise
            except TransientLLMError:
                if attempt >= self._max_attempts:
                    raise
                delay = min(self._max_delay_seconds, self._base_delay_seconds * (2 ** (attempt - 1)))
                jitter = delay * self._jitter_factor * self._random()
                self._sleep(delay + jitter)

        raise RuntimeError("Retry loop exited unexpectedly")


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
