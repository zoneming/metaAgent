from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

_DISCONNECT = object()


class WebSocketDisconnect(Exception):
    """Raised when a websocket client disconnects."""


class HTTPException(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class Response:
    def __init__(
        self,
        content: bytes | str | object = b"",
        *,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        media_type: str | None = None,
    ) -> None:
        self.content = content
        self.status_code = status_code
        self.headers = headers or {}
        self.media_type = media_type


class UploadFile:
    def __init__(self, filename: str, file, content_type: str | None = None) -> None:
        self.filename = filename
        self.file = file
        self.content_type = content_type

    async def read(self) -> bytes:
        return await asyncio.to_thread(self.file.read)


def Form(default):
    return default


def File(default):
    return default


@dataclass(frozen=True)
class Route:
    method: str
    path: str
    endpoint: Callable
    status_code: int = 200


class WebSocket:
    def __init__(self, incoming, outgoing) -> None:
        self._incoming = incoming
        self._outgoing = outgoing

    async def accept(self) -> None:
        return None

    async def receive_json(self):
        message = await asyncio.to_thread(self._incoming.get)
        if message is _DISCONNECT:
            raise WebSocketDisconnect("client disconnected")
        return message

    async def send_json(self, data) -> None:
        await asyncio.to_thread(self._outgoing.put, data)


class APIRouter:
    def __init__(self, prefix: str = "", tags=None) -> None:
        self.prefix = prefix.rstrip("/")
        self.tags = tags or []
        self.websocket_routes: dict[str, Callable[[WebSocket], Awaitable[None]]] = {}
        self.http_routes: list[Route] = []

    def websocket(self, path: str):
        def decorator(func: Callable[[WebSocket], Awaitable[None]]):
            self.websocket_routes[path] = func
            return func

        return decorator

    def post(self, path: str, status_code: int = 200):
        full_path = f"{self.prefix}{path}" if path else self.prefix

        def decorator(func: Callable):
            self.http_routes.append(
                Route(
                    method="POST",
                    path=full_path or "/",
                    endpoint=func,
                    status_code=status_code,
                )
            )
            return func

        return decorator


class FastAPI:
    def __init__(self) -> None:
        self.websocket_routes: dict[str, Callable[[WebSocket], Awaitable[None]]] = {}
        self.http_routes: list[Route] = []
        self.state = type("State", (), {})()

    def include_router(self, router: APIRouter) -> None:
        self.websocket_routes.update(router.websocket_routes)
        self.http_routes.extend(router.http_routes)
