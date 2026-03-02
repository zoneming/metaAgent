from __future__ import annotations

from uuid import uuid4

from backend.errors.types import NormalizedError
from backend.llm.client import RateLimitLLMError, TransientLLMError


def map_exception(error: Exception, trace_id: str | None = None) -> NormalizedError:
    identifier = trace_id or uuid4().hex

    if isinstance(error, RateLimitLLMError):
        return NormalizedError(
            code="rate_limited",
            message="The service is currently rate limited. Please try again shortly.",
            retry_after_sec=error.retry_after_sec,
            trace_id=identifier,
        )

    if isinstance(error, TransientLLMError):
        return NormalizedError(
            code="temporary_unavailable",
            message="The service is temporarily unavailable. Please try again.",
            retry_after_sec=None,
            trace_id=identifier,
        )

    return NormalizedError(
        code="internal_error",
        message="Something went wrong while processing your request. Please try again.",
        retry_after_sec=None,
        trace_id=identifier,
    )
