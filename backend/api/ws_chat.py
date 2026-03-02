from __future__ import annotations

import asyncio
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.chat.repository import ChatRepository
from backend.chat.service import ChatService
from backend.chat.session_manager import SessionManager
from backend.errors.mapper import map_exception
from backend.events.schema import (
    AckEvent,
    CancelledEvent,
    ClientMessage,
    ConversationEvent,
    ErrorEvent,
    parse_client_message,
    serialize_server_event,
)


def build_router(
    session_manager: SessionManager,
    repository: ChatRepository,
    chat_service: ChatService,
) -> APIRouter:
    router = APIRouter()

    @router.websocket("/ws/chat")
    async def chat_socket(websocket: WebSocket) -> None:
        await websocket.accept()
        current_conversation_id = repository.create_conversation()
        await session_manager.register_socket(current_conversation_id, websocket)

        async def emit(event, persist: bool = True) -> None:
            payload = serialize_server_event(event)
            await websocket.send_json(payload)
            if not persist:
                return
            conversation_id = payload.get("conversation_id")
            if not conversation_id:
                return
            repository.append_event(
                conversation_id=str(conversation_id),
                run_id=payload.get("run_id"),
                event_type=str(payload["type"]),
                payload=payload,
            )

        await emit(ConversationEvent(conversation_id=current_conversation_id))

        async def run_stream(run_id: str, conversation_id: str, content: str) -> None:
            try:
                await chat_service.run_message(
                    run_id=run_id,
                    conversation_id=conversation_id,
                    content=content,
                    emit=emit,
                )
            except asyncio.CancelledError:
                return
            except Exception as exc:  # noqa: BLE001
                normalized = map_exception(exc)
                await emit(
                    ErrorEvent(
                        run_id=run_id,
                        conversation_id=conversation_id,
                        message=normalized.message,
                        code=normalized.code,
                        retry_after_sec=normalized.retry_after_sec,
                        trace_id=normalized.trace_id,
                    )
                )
            finally:
                await session_manager.pop(run_id)

        try:
            while True:
                payload = await websocket.receive_json()
                message: ClientMessage = parse_client_message(payload)
                if message.type == "new_conversation":
                    previous_conversation_id = current_conversation_id
                    current_conversation_id = repository.create_conversation()
                    await session_manager.move_socket(
                        websocket,
                        previous_conversation_id,
                        current_conversation_id,
                    )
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
                    repository.create_conversation(conversation_id)
                    run_id = uuid4().hex
                    repository.append_message(
                        conversation_id=conversation_id,
                        role="user",
                        content=message.content,
                        run_id=run_id,
                    )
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
        except Exception as exc:  # noqa: BLE001
            normalized = map_exception(exc)
            await emit(
                ErrorEvent(
                    run_id=None,
                    conversation_id=current_conversation_id,
                    message=normalized.message,
                    code=normalized.code,
                    retry_after_sec=normalized.retry_after_sec,
                    trace_id=normalized.trace_id,
                )
            )
        finally:
            await session_manager.remove_socket(websocket)

    return router
