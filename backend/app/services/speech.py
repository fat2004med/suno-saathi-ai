"""Speech generation: chooses the provider, enforces profile permissions, stores
the generated audio privately and labels it as AI-generated."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ProviderError
from app.models import GeneratedAudio, User, VoiceProfile
from app.schemas.models import AudioOut
from app.security.auth import create_media_token, now_utc
from app.services import storage
from app.services.profiles import require_use_allowed
from app.voice.providers import SynthResult, VoiceRef, get_clone_provider, get_standard_tts

EXT = {"audio/mpeg": "mp3", "audio/wav": "wav", "audio/x-wav": "wav", "audio/ogg": "ogg", "audio/mp4": "m4a"}


def voice_ref_for(db: Session, profile: VoiceProfile) -> VoiceRef:
    ref_wav = None
    if profile.reference_audio_path and storage.exists(profile.reference_audio_path):
        ref_wav = storage.read_bytes(profile.reference_audio_path, profile.reference_encrypted)
    return VoiceRef(
        profile_id=profile.id,
        provider_voice_ref=profile.provider_voice_ref,
        reference_wav=ref_wav,
        reference_text=profile.reference_text or "",
        language=profile.language,
        display_name=profile.display_name,
    )


def media_url(user_id: str, kind: str, rid: str) -> str:
    return f"/api/media/{kind}/{rid}?token={create_media_token(user_id, kind, rid)}"


def store_generated(db: Session, user: User, r: SynthResult, text: str, profile: VoiceProfile | None, purpose: str) -> GeneratedAudio:
    rel, enc = storage.save_bytes(user.id, "generated", r.audio, EXT.get(r.mime_type, "bin"))
    ga = GeneratedAudio(
        owner_id=user.id,
        profile_id=profile.id if profile else None,
        file_path=rel,
        mime_type=r.mime_type,
        text=text[:4000],
        provider=r.provider,
        voice_label=r.voice_label,
        purpose=purpose,
        is_ai_generated=True,
        encrypted=enc,
    )
    db.add(ga)
    db.flush()
    return ga


def audio_out(user: User, ga: GeneratedAudio, is_clone: bool, profile: VoiceProfile | None) -> AudioOut:
    if profile is not None:
        label = (f"AI-generated voice of {profile.display_name} — not the real person"
                 if is_clone else f"AI test voice for {profile.display_name} — not a clone, not the real person")
    else:
        label = "AI assistant voice"
    return AudioOut(
        audio_id=ga.id,
        url=media_url(user.id, "generated", ga.id),
        mime_type=ga.mime_type,
        voice_label=ga.voice_label,
        provider=ga.provider,
        is_ai_generated=True,
        is_clone=is_clone,
        label=label,
    )


async def speak(
    db: Session,
    user: User,
    text: str,
    *,
    profile: VoiceProfile | None = None,
    use_case: str = "assistant",
    language: str = "ur",
    preview: bool = False,
) -> tuple[GeneratedAudio, AudioOut]:
    settings = user.settings
    if profile is not None:
        require_use_allowed(profile, use_case, allow_unapproved=preview)
        provider = get_clone_provider(profile.provider) if profile.provider else get_clone_provider()
        vs = profile.voice_settings or {}
        ref = voice_ref_for(db, profile)
        if preview:
            r = await provider.generate_preview(ref, text or None, speed=float(vs.get("speed", 1.0)))
        else:
            r = await provider.synthesize_speech(
                text, language=language, speed=float(vs.get("speed", 1.0)), pitch=int(vs.get("pitch", 0)), voice=ref,
                gender=vs.get("gender", "female"),
            )
        if ref.provider_voice_ref != profile.provider_voice_ref:  # provider re-registered the voice
            profile.provider_voice_ref = ref.provider_voice_ref
        profile.last_used_at = now_utc()
    else:
        provider = get_standard_tts()
        r = await provider.synthesize_speech(
            text, gender=settings.assistant_voice if settings else "female", language=language,
            speed=settings.speech_rate if settings else 1.0,
        )
    ga = store_generated(db, user, r, text, profile, "preview" if preview else use_case)
    return ga, audio_out(user, ga, r.is_clone, profile)


async def try_speak(db, user, text, **kw) -> tuple[AudioOut | None, str | None]:
    try:
        _, out = await speak(db, user, text, **kw)
        return out, None
    except ProviderError as e:
        return None, e.message
    except AppError as e:
        return None, e.detail["message"] if isinstance(e.detail, dict) else str(e.detail)


def cleanup_generated(db: Session) -> int:
    """Delete generated audio past the retention period (documented in PRIVACY.md)."""
    cutoff = now_utc() - timedelta(days=get_settings().generated_audio_retention_days)
    old = db.scalars(select(GeneratedAudio).where(GeneratedAudio.created_at < cutoff)).all()
    for ga in old:
        storage.delete(ga.file_path)
        db.delete(ga)
    db.commit()
    return len(old)
