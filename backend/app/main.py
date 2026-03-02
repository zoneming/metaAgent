from __future__ import annotations

from fastapi import FastAPI

from backend.api.ws_chat import build_router
from backend.chat.repository import ChatRepository
from backend.chat.session_manager import SessionManager


def create_app(db_path: str = ":memory:") -> FastAPI:
    app = FastAPI()
    app.state.db_path = db_path
    app.state.session_manager = SessionManager()
    app.state.repository = ChatRepository(db_path=db_path)
    app.include_router(build_router(app.state.session_manager, app.state.repository))
    return app
