from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SandboxExecutionRequest(BaseModel):
    expression: str = Field(min_length=1, max_length=1_000)


class SandboxErrorEnvelope(BaseModel):
    code: str
    message: str


class SandboxExecutionResponse(BaseModel):
    ok: bool
    result: str | None = None
    error: SandboxErrorEnvelope | None = None

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"ok": self.ok}
        if self.result is not None:
            payload["result"] = self.result
        if self.error is not None:
            payload["error"] = {
                "code": self.error.code,
                "message": self.error.message,
            }
        return payload

