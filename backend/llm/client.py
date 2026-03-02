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
