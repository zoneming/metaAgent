from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ErrorCode = Literal["rate_limited", "temporary_unavailable", "internal_error"]


@dataclass(frozen=True)
class NormalizedError:
    code: ErrorCode
    message: str
    trace_id: str
    retry_after_sec: int | None = None
