"""Voice-processing pipeline (runs as a background task):

1 receive -> 2 validate -> 3 normalize -> 4 detect speech -> 5 drop unusable
segments -> 6 prepare reference -> 7 create/configure provider voice -> 8 store
securely -> 9 test synthesis -> 10 wait for the user to approve or discard.
"""
from __future__ import annotations

import asyncio
import logging

import numpy as np
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.errors import ProviderError
from app.models import GeneratedAudio, User, VoiceProcessingJob, VoiceProfile, VoiceSample
from app.security.auth import now_utc
from app.services import storage
from app.services.profiles import active_consent
from app.services.speech import speak
from app.voice.audio_analysis import TARGET_SR, AudioValidationError, analyze, prepare_reference, to_wav_bytes
from app.voice.providers import get_clone_provider

log = logging.getLogger("suno.processing")


def _update(db, job: VoiceProcessingJob, stage: str, progress: int, message: str) -> None:
    job.stage, job.progress, job.message = stage, progress, message
    db.commit()


async def run_processing_job(job_id: str) -> None:
    db = SessionLocal()
    job = db.get(VoiceProcessingJob, job_id)
    if job is None:
        db.close()
        return
    profile = db.get(VoiceProfile, job.profile_id)
    user = db.get(User, job.owner_id)
    try:
        job.status = "running"
        _update(db, job, "validating", 5, "Checking consent and recordings")
        if active_consent(profile) is None:
            raise ValueError("Consent is missing or was revoked.")
        samples = db.scalars(
            select(VoiceSample).where(VoiceSample.profile_id == profile.id, VoiceSample.is_consent_statement.is_(False))
        ).all()
        if not samples:
            raise ValueError("Add at least one voice recording first.")

        _update(db, job, "analyzing", 20, "Normalizing audio and detecting speech")
        analysed = []
        for s in samples:
            data = storage.read_bytes(s.file_path, s.encrypted)
            try:
                rep, x = await asyncio.to_thread(analyze, data, 900, 1)
            except AudioValidationError as e:
                log.info("skip sample %s: %s", s.id, e.message)
                continue
            analysed.append((rep, x, s))
        if not analysed:
            raise ValueError("None of the recordings contained usable speech.")

        _update(db, job, "preparing", 45, "Removing unusable parts and preparing reference audio")
        analysed.sort(key=lambda t: (t[0].quality_score, t[0].speech_seconds), reverse=True)
        best_rep, best_x, best_sample = analysed[0]
        ref = await asyncio.to_thread(prepare_reference, best_x, TARGET_SR, best_rep.segments)
        total_speech = sum(r.speech_seconds for r, _, _ in analysed)
        notes: list[str] = []
        if total_speech < 6:
            notes.append("Less than 6 seconds of clear speech. Add more recordings for better similarity.")
        if best_rep.quality_score < 60:
            notes.append("Recording quality is low. A quiet room and a closer microphone will help.")
        if not best_sample.transcript:
            notes.append("Adding a transcript of the reference recording improves most cloning engines.")
        notes.extend(best_rep.issues[:3])
        quality = round(float(np.clip(best_rep.quality_score * min(1.0, total_speech / 10), 0, 100)), 1)

        storage.delete(profile.reference_audio_path)
        rel, enc = storage.save_bytes(user.id, "references", to_wav_bytes(ref, TARGET_SR), "wav")
        profile.reference_audio_path, profile.reference_encrypted = rel, enc
        profile.reference_text = best_sample.transcript or ""
        profile.quality_score = quality
        profile.quality_notes = notes
        db.commit()

        _update(db, job, "creating_voice", 65, "Configuring the voice with the selected engine")
        provider = get_clone_provider()
        from app.services.speech import voice_ref_for

        ref_obj = voice_ref_for(db, profile)
        if profile.provider and profile.provider_voice_ref:
            await get_clone_provider(profile.provider).delete_voice_profile(profile.provider_voice_ref)
        profile.provider_voice_ref = await provider.create_voice_profile(ref_obj)
        profile.provider = provider.name
        db.commit()

        _update(db, job, "test_synthesis", 85, "Generating a test preview")
        await speak(db, user, "", profile=profile, use_case="personal_talk", language=profile.language, preview=True)
        profile.status = "preview_ready"
        job.status = "succeeded"
        job.progress = 100
        job.stage = "done"
        job.message = "Preview ready. Listen and approve or discard."
        job.finished_at = now_utc()
        db.commit()
    except (ValueError, ProviderError) as e:
        db.rollback()
        msg = e.message if isinstance(e, ProviderError) else str(e)
        job = db.get(VoiceProcessingJob, job_id)
        profile = db.get(VoiceProfile, job.profile_id)
        job.status, job.error, job.message, job.finished_at = "failed", msg, msg, now_utc()
        profile.status = "failed"
        db.commit()
    except Exception as e:  # noqa: BLE001
        log.exception("processing failed")
        db.rollback()
        job = db.get(VoiceProcessingJob, job_id)
        profile = db.get(VoiceProfile, job.profile_id)
        job.status, job.error, job.message, job.finished_at = "failed", "Unexpected processing error.", "Unexpected processing error. Please try again.", now_utc()
        profile.status = "failed"
        db.commit()
    finally:
        db.close()


def latest_preview(db, profile_id: str) -> GeneratedAudio | None:
    return db.scalars(
        select(GeneratedAudio).where(GeneratedAudio.profile_id == profile_id, GeneratedAudio.purpose == "preview")
        .order_by(GeneratedAudio.created_at.desc())
    ).first()
