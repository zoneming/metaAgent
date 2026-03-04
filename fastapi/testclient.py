from __future__ import annotations

import asyncio
import inspect
import queue
import re
import threading
from dataclasses import dataclass
from typing import get_type_hints

from .app import HTTPException, Response, UploadFile, WebSocket, _DISCONNECT


@dataclass
class _Response:
    status_code: int
    payload: object
    headers: dict[str, str]

    def json(self):
        return self.payload

    @property
    def content(self) -> bytes:
        if isinstance(self.payload, bytes):
            return self.payload
        if isinstance(self.payload, str):
            return self.payload.encode("utf-8")
        return str(self.payload).encode("utf-8")


class _WebSocketSession:
    def __init__(self, app, path: str) -> None:
        self._app = app
        self._path = path
        self._incoming: queue.Queue = queue.Queue()
        self._outgoing: queue.Queue = queue.Queue()
        self._exception: Exception | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self):
        handler = self._app.websocket_routes.get(self._path)
        if handler is None:
            raise ValueError(f"No websocket route registered for {self._path}")

        def run_handler() -> None:
            websocket = WebSocket(self._incoming, self._outgoing)
            try:
                asyncio.run(handler(websocket))
            except Exception as exc:  # pragma: no cover - test helper safety
                self._exception = exc

        self._thread = threading.Thread(target=run_handler, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def send_json(self, data) -> None:
        self._assert_healthy()
        self._incoming.put(data)

    def receive_json(self, timeout: float = 1.0):
        self._assert_healthy()
        try:
            return self._outgoing.get(timeout=timeout)
        except queue.Empty as exc:
            raise TimeoutError("No websocket message received in time") from exc

    def close(self) -> None:
        self._incoming.put(_DISCONNECT)
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._assert_healthy(allow_stopped=True)

    def _assert_healthy(self, allow_stopped: bool = False) -> None:
        if self._exception is not None:
            raise self._exception
        if not allow_stopped and self._thread is not None and not self._thread.is_alive():
            raise RuntimeError("WebSocket handler stopped unexpectedly")


class TestClient:
    def __init__(self, app) -> None:
        self._app = app

    def websocket_connect(self, path: str) -> _WebSocketSession:
        return _WebSocketSession(self._app, path)

    def post(self, path: str, data=None, files=None, json=None) -> _Response:
        route, params = self._resolve_route("POST", path)
        if route is None:
            return _Response(status_code=404, payload={"detail": "Not Found"}, headers={})

        signature = inspect.signature(route.endpoint)
        type_hints = get_type_hints(route.endpoint)
        kwargs = dict(params)

        if data:
            kwargs.update(data)

        if files:
            for key, file_spec in files.items():
                filename, file_obj, content_type = file_spec
                kwargs[key] = UploadFile(filename=filename, file=file_obj, content_type=content_type)

        if json is not None:
            body_param = signature.parameters.get("body")
            if body_param is not None:
                annotation = type_hints.get("body", body_param.annotation)
                if hasattr(annotation, "model_validate"):
                    kwargs["body"] = annotation.model_validate(json)
                else:
                    kwargs["body"] = json

        try:
            result = route.endpoint(**kwargs)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
            if isinstance(result, Response):
                headers = {str(key).lower(): str(value) for key, value in result.headers.items()}
                if result.media_type:
                    headers["content-type"] = result.media_type
                return _Response(
                    status_code=result.status_code,
                    payload=result.content,
                    headers=headers,
                )
            return _Response(status_code=route.status_code, payload=result, headers={})
        except HTTPException as exc:
            return _Response(status_code=exc.status_code, payload={"detail": exc.detail}, headers={})

    def _resolve_route(self, method: str, path: str):
        for route in self._app.http_routes:
            if route.method != method:
                continue
            params = _match_route(route.path, path)
            if params is not None:
                return route, params
        return None, {}


def _match_route(template: str, path: str):
    pattern = "^" + re.sub(r"\{([^}]+)\}", r"(?P<\1>[^/]+)", template.rstrip("/")) + "/?$"
    match = re.match(pattern, path)
    if match is None:
        return None
    return match.groupdict()
