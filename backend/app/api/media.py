"""Private audio/image delivery through short-lived signed links.
No storage directory is ever exposed as static files."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.models import GeneratedAudio, OriginalRecording, User, VoiceProfile, VoiceSample
from app.security.auth import decode_token, get_current_user
from app.services import storage
from app.services.speech import media_url

router = APIRouter(prefix="/api/media", tags=["media"])

KINDS = {"generated": GeneratedAudio, "recording": OriginalRecording, "sample": VoiceSample, "photo": VoiceProfile}


def _resolve(db: Session, kind: str, rid: str, user_id: str):
    model = KINDS.get(kind)
    if model is None:
        raise not_found("Media")
    obj = db.get(model, rid)
    if obj is None or obj.owner_id != user_id:
        raise not_found("Media")
    if kind == "photo":
        if not obj.photo_path:
            raise not_found("Photo")
        ext = obj.photo_path.rsplit(".", 1)[-1]
        return obj.photo_path, False, {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[ext], {}
    headers = {}
    if kind == "generated":
        headers["X-AI-Generated"] = "true"
        headers["X-Voice-Label"] = (obj.voice_label or "")[:100].encode("ascii", "ignore").decode()
    else:
        headers["X-AI-Generated"] = "false"
    return obj.file_path, obj.encrypted, obj.mime_type or "application/octet-stream", headers


@router.get("/{kind}/{rid}/link")
def get_link(kind: str, rid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _resolve(db, kind, rid, user.id)
    return {"url": media_url(user.id, kind, rid)}


@router.get("/{kind}/{rid}")
def stream(kind: str, rid: str, token: str = Query(...), db: Session = Depends(get_db)):
    data = decode_token(token, "media")
    if data.get("kind") != kind or data.get("rid") != rid:
        raise AppError(403, "invalid_link", "This media link is not valid.")
    path, enc, mime, headers = _resolve(db, kind, rid, data["sub"])
    if not storage.exists(path):
        raise not_found("Media file")
    headers["Cache-Control"] = "private, no-store"
    return Response(storage.read_bytes(path, enc), media_type=mime, headers=headers)
