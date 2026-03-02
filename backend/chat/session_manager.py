from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket


@dataclass
class RunSession:
    task: asyncio.Task
    conversation_id: str


class SessionManager:
    def __init__(self) -> None:
        self._tasks: dict[str, RunSession] = {}
        self._sockets: dict[str, list[WebSocket]] = {}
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

    async def register_socket(self, conversation_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            sockets = self._sockets.setdefault(conversation_id, [])
            if websocket not in sockets:
                sockets.append(websocket)

    async def move_socket(
        self,
        websocket: WebSocket,
        old_conversation_id: str,
        new_conversation_id: str,
    ) -> None:
        async with self._lock:
            old_sockets = self._sockets.get(old_conversation_id, [])
            if websocket in old_sockets:
                old_sockets.remove(websocket)
                if not old_sockets:
                    self._sockets.pop(old_conversation_id, None)

            new_sockets = self._sockets.setdefault(new_conversation_id, [])
            if websocket not in new_sockets:
                new_sockets.append(websocket)

    async def remove_socket(self, websocket: WebSocket) -> None:
        async with self._lock:
            empty_keys: list[str] = []
            for conversation_id, sockets in self._sockets.items():
                if websocket in sockets:
                    sockets.remove(websocket)
                if not sockets:
                    empty_keys.append(conversation_id)
            for conversation_id in empty_keys:
                self._sockets.pop(conversation_id, None)

    async def broadcast(self, conversation_id: str, payload: dict[str, Any]) -> None:
        async with self._lock:
            sockets = list(self._sockets.get(conversation_id, []))

        if not sockets:
            return

        stale: list[WebSocket] = []
        for websocket in sockets:
            try:
                await websocket.send_json(payload)
            except Exception:  # noqa: BLE001
                stale.append(websocket)

        if stale:
            async with self._lock:
                active = self._sockets.get(conversation_id, [])
                for websocket in stale:
                    if websocket in active:
                        active.remove(websocket)
                if not active:
                    self._sockets.pop(conversation_id, None)
