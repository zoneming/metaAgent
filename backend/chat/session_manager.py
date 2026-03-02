from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass
class RunSession:
    task: asyncio.Task
    conversation_id: str


class SessionManager:
    def __init__(self) -> None:
        self._tasks: dict[str, RunSession] = {}
        self._lock = asyncio.Lock()

    async def register(self, run_id: str, conversation_id: str, task: asyncio.Task) -> None:
        async with self._lock:
            self._tasks[run_id] = RunSession(task=task, conversation_id=conversation_id)

    async def pop(self, run_id: str) -> RunSession | None:
        async with self._lock:
            return self._tasks.pop(run_id, None)

    async def cancel(self, run_id: str) -> RunSession | None:
        session = await self.pop(run_id)
        if session is None:
            return None
        if not session.task.done():
            session.task.cancel()
        return session
