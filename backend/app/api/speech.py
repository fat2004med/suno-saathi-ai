from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import read_upload
from app.core.database import get_db
from app.core.errors import AppError, ProviderError, bad_request
from app.models import User
from app.schemas.models import AudioOut, SpeakIn
from app.security.auth import get_current_user
from app.services.profiles import get_owned_profile
from app.services.speech import speak
from app.speech.stt import get_stt
from app.voice.audio_analysis import ALLOWED_EXTENSIONS, extension_of

router = APIRouter(prefix="/api/speech", tags=["speech"])


@router.post("/transcribe")
async def transcribe(file: UploadFile = File(...), language: str | None = Form(None), user: User = Depends(get_current_user)):
    if extension_of(file.filename or "") not in ALLOWED_EXTENSIONS:
        raise bad_request("Unsupported audio format.", "unsupported_format")
    data = await read_upload(file, 10 * 1024 * 1024)
    try:
        t = await get_stt().transcribe(data, file.filename or "audio.m4a", language)
    except ProviderError as e:
        raise AppError(503, "stt_unavailable", e.message, retryable=e.retryable) from e
    return {"text": t.text, "language": t.language, "provider": t.provider}


@router.post("/speak", response_model=AudioOut)
async def speak_text(body: SpeakIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Read text aloud with the assistant voice or a separately authorized profile
    (reminders, explanations, notes). Profile permissions are enforced."""
    profile = get_owned_profile(db, user, body.profile_id) if body.profile_id else None
    lang = body.language or (profile.language if profile else user.settings.preferred_language)
    try:
        _, out = await speak(db, user, body.text, profile=profile, use_case=body.use_case if profile else "assistant", language=lang)
    except ProviderError as e:
        raise AppError(503, "tts_unavailable", e.message, retryable=e.retryable) from e
    db.commit()
    return out
