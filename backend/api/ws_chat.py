from __future__ import annotations

import asyncio
from collections.abc import Iterable
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.chat.session_manager import SessionManager
from backend.events.schema import (
    AckEvent,
    CancelledEvent,
    ClientMessage,
    ConversationEvent,
    DoneEvent,
    ErrorEvent,
    StepCompletedEvent,
    StepStartedEvent,
    TokenEvent,
    parse_client_message,
    serialize_server_event,
)


def default_token_generator(content: str) -> Iterable[str]:
    for token in ["Echo:"] + content.split():
        yield token


def build_router(session_manager: SessionManager) -> APIRouter:
    router = APIRouter()

    @router.websocket("/ws/chat")
    async def chat_socket(websocket: WebSocket) -> None:
        await websocket.accept()
        current_conversation_id = uuid4().hex
        await websocket.send_json(
            serialize_server_event(ConversationEvent(conversation_id=current_conversation_id))
        )

        async def emit(event) -> None:
            await websocket.send_json(serialize_server_event(event))

        async def run_stream(run_id: str, conversation_id: str, content: str) -> None:
            assistant_tokens: list[str] = []
            try:
                await emit(
                    StepStartedEvent(
                        run_id=run_id,
                        conversation_id=conversation_id,
                        step="assistant_generation",
                    )
                )
                for token in default_token_generator(content):
                    await emit(TokenEvent(run_id=run_id, conversation_id=conversation_id, token=token))
                    assistant_tokens.append(token)
                    await asyncio.sleep(0.01)
                await emit(
                    StepCompletedEvent(
                        run_id=run_id,
                        conversation_id=conversation_id,
                        step="assistant_generation",
                    )
                )
                await emit(DoneEvent(run_id=run_id, conversation_id=conversation_id))
            except asyncio.CancelledError:
                return
            finally:
                await session_manager.pop(run_id)

        try:
            while True:
                payload = await websocket.receive_json()
                message: ClientMessage = parse_client_message(payload)
                if message.type == "new_conversation":
                    current_conversation_id = uuid4().hex
                    await emit(ConversationEvent(conversation_id=current_conversation_id))
                    continue

                if message.type == "cancel":
                    cancelled = await session_manager.cancel(message.run_id)
                    if cancelled is not None:
                        await emit(
                            CancelledEvent(
                                run_id=message.run_id,
                                conversation_id=cancelled.conversation_id,
                            )
                        )
                    continue

                if message.type == "send":
                    conversation_id = message.conversation_id or current_conversation_id
                    run_id = uuid4().hex
                    await emit(AckEvent(run_id=run_id, conversation_id=conversation_id))
                    stream_task = asyncio.create_task(
                        run_stream(
                            run_id=run_id,
                            conversation_id=conversation_id,
                            content=message.content,
                        )
                    )
                    await session_manager.register(run_id, conversation_id, stream_task)
                    continue
        except WebSocketDisconnect:
            return
        except Exception as exc:
            await websocket.send_json(
                serialize_server_event(
                    ErrorEvent(
                        run_id=None,
                        conversation_id=current_conversation_id,
                        message=str(exc),
                    )
                )
            )

    return router
