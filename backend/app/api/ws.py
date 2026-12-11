"""WebSocket channel for real-time conversation.

Client -> server JSON messages:
  {"type": "text", "text": "...", "want_audio": true}
  {"type": "audio", "data": "<base64 m4a/wav>", "filename": "turn.m4a"}
  {"type": "ping"}
Server -> client events: ready, status, transcript, reply, error, pong.
"""
from __future__ import annotations

import base64
import binascii

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.conversations.engine import handle_turn
from app.core.database import SessionLocal
from app.core.errors import AppError, ProviderError
from app.models import Conversation
from app.security.auth import user_from_ws_token
from app.speech.stt import get_stt

router = APIRouter()


@router.websocket("/ws/conversations/{conversation_id}")
async def conversation_ws(websocket: WebSocket, conversation_id: str, token: str):
    db = SessionLocal()
    try:
        try:
            user = user_from_ws_token(token, db)
        except AppError:
            await websocket.close(code=4401)
            return
        conv = db.get(Conversation, conversation_id)
        if not conv or conv.owner_id != user.id:
            await websocket.close(code=4404)
            return
        await websocket.accept()
        await websocket.send_json({"type": "ready", "conversation_id": conv.id})
        while True:
            msg = await websocket.receive_json()
            kind = msg.get("type")
            if kind == "ping":
                await websocket.send_json({"type": "pong"})
                continue
            try:
                if kind == "audio":
                    await websocket.send_json({"type": "status", "stage": "transcribing"})
                    try:
                        raw = base64.b64decode(msg.get("data", ""), validate=True)
                    except (binascii.Error, ValueError):
                        await websocket.send_json({"type": "error", "code": "bad_audio", "message": "Audio data is invalid."})
                        continue
                    if len(raw) > 10 * 1024 * 1024:
                        await websocket.send_json({"type": "error", "code": "too_large", "message": "Audio is too long."})
                        continue
                    tr = await get_stt().transcribe(raw, msg.get("filename", "turn.m4a"), conv.language)
                    text = tr.text
                    await websocket.send_json({"type": "transcript", "text": text})
                elif kind == "text":
                    text = str(msg.get("text", "")).strip()[:4000]
                else:
                    await websocket.send_json({"type": "error", "code": "unknown_type", "message": "Unknown message type."})
                    continue
                if not text:
                    await websocket.send_json({"type": "error", "code": "no_speech", "message": "No speech was detected."})
                    continue
                await websocket.send_json({"type": "status", "stage": "thinking"})
                db.refresh(conv)
                turn = await handle_turn(db, user, conv, text, want_audio=bool(msg.get("want_audio", True)))
                await websocket.send_json({"type": "reply", "turn": turn.model_dump(mode="json")})
            except ProviderError as e:
                await websocket.send_json({"type": "error", "code": "provider_unavailable", "message": e.message, "retryable": e.retryable})
            except AppError as e:
                await websocket.send_json({"type": "error", **(e.detail if isinstance(e.detail, dict) else {"message": str(e.detail)})})
    except WebSocketDisconnect:
        pass
    finally:
        db.close()
