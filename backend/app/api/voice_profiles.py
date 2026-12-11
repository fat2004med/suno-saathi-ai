from __future__ import annotations

import io
import json
import zipfile

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import read_upload
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, bad_request, forbidden, not_found
from app.models import (
    USE_CASES,
    ConsentRecord,
    User,
    VoiceProcessingJob,
    VoiceProfile,
    VoiceSample,
)
from app.schemas.models import (
    AudioOut,
    ConsentIn,
    ConsentOut,
    JobOut,
    PermissionOut,
    PermissionsPatch,
    PreviewIn,
    VoiceProfileIn,
    VoiceProfileOut,
    VoiceProfileUpdate,
    VoiceSampleOut,
)
from app.security.auth import get_current_user, now_utc
from app.services import storage
from app.services.audit import audit
from app.services.processing import latest_preview, run_processing_job
from app.services.profiles import (
    LOCKED_USE_CASES,
    active_consent,
    ensure_permissions,
    get_owned_profile,
    profile_out,
    validate_consent,
)
from app.services.speech import audio_out, speak
from app.voice.audio_analysis import ALLOWED_EXTENSIONS, AudioValidationError, analyze, extension_of

router = APIRouter(prefix="/api", tags=["voice-profiles"])

IMAGE_MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG": "png", b"RIFF": "webp"}


@router.post("/voice-profiles", response_model=VoiceProfileOut, status_code=201)
def create_profile(body: VoiceProfileIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = VoiceProfile(owner_id=user.id, **body.model_dump(exclude={"voice_settings"}), voice_settings=body.voice_settings.model_dump())
    db.add(p)
    db.flush()
    ensure_permissions(db, p)
    audit(db, user.id, "voice_profile.create", "voice_profile", p.id, request, relationship=p.relationship_label)
    db.commit()
    return profile_out(db, p)


@router.get("/voice-profiles", response_model=list[VoiceProfileOut])
def list_profiles(kind: str | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(VoiceProfile).where(VoiceProfile.owner_id == user.id, VoiceProfile.status != "deleted")
    if kind:
        q = q.where(VoiceProfile.kind == kind)
    rows = db.scalars(q.order_by(VoiceProfile.created_at.desc())).all()
    out = [profile_out(db, p) for p in rows]
    db.commit()
    return out


@router.get("/voice-profiles/{profile_id}", response_model=VoiceProfileOut)
def get_profile(profile_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    out = profile_out(db, p)
    db.commit()
    return out


@router.patch("/voice-profiles/{profile_id}", response_model=VoiceProfileOut)
def update_profile(profile_id: str, body: VoiceProfileUpdate, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    data = body.model_dump(exclude_none=True)
    status = data.pop("status", None)
    if "voice_settings" in data:
        p.voice_settings = {**(p.voice_settings or {}), **data.pop("voice_settings")}
    for k, v in data.items():
        setattr(p, k, v)
    if status == "approved":
        if p.status not in ("preview_ready", "approved"):
            raise AppError(409, "not_ready", "Listen to the preview before approving this voice.")
        if active_consent(p) is None:
            raise forbidden("Consent is missing or revoked.")
        p.status = "approved"
        audit(db, user.id, "voice_profile.approve", "voice_profile", p.id, request)
    elif status == "discarded":
        storage.delete(p.reference_audio_path)
        p.reference_audio_path = None
        p.provider_voice_ref = None
        p.status = "discarded"
        audit(db, user.id, "voice_profile.discard", "voice_profile", p.id, request)
    db.commit()
    return profile_out(db, p)


async def _delete_profile(db: Session, user: User, p: VoiceProfile, request: Request | None) -> None:
    from app.voice.providers import get_clone_provider

    if p.provider and p.provider_voice_ref:
        await get_clone_provider(p.provider).delete_voice_profile(p.provider_voice_ref)
    for s in p.samples:
        storage.delete(s.file_path)
    from app.models import GeneratedAudio

    for ga in db.scalars(select(GeneratedAudio).where(GeneratedAudio.profile_id == p.id)).all():
        storage.delete(ga.file_path)
    storage.delete(p.reference_audio_path)
    storage.delete(p.photo_path)
    audit(db, user.id, "voice_profile.delete", "voice_profile", p.id, request)
    db.delete(p)
    db.commit()


@router.delete("/voice-profiles/{profile_id}", status_code=204)
async def delete_profile(profile_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    await _delete_profile(db, user, p, request)


# ---------------------------------------------------------------- photo
@router.post("/voice-profiles/{profile_id}/photo", response_model=VoiceProfileOut)
async def upload_photo(profile_id: str, file: UploadFile = File(...), db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    data = await read_upload(file, 5 * 1024 * 1024)
    ext = next((e for m, e in IMAGE_MAGIC.items() if data.startswith(m)), None)
    if ext is None or (ext == "webp" and data[8:12] != b"WEBP"):
        raise bad_request("Please choose a JPG, PNG or WEBP image.", "invalid_image")
    storage.delete(p.photo_path)
    p.photo_path, _ = storage.save_bytes(user.id, "photos", data, ext)
    db.commit()
    return profile_out(db, p)


# ---------------------------------------------------------------- samples
@router.post("/voice-profiles/{profile_id}/samples", response_model=VoiceSampleOut, status_code=201)
async def upload_sample(
    profile_id: str,
    request: Request,
    file: UploadFile = File(...),
    transcript: str = Form(default=""),
    is_consent_statement: bool = Form(default=False),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = get_owned_profile(db, user, profile_id)
    ext = extension_of(file.filename or "")
    if ext not in ALLOWED_EXTENSIONS:
        raise bad_request(f"Unsupported format '.{ext}'. Use WAV, MP3, M4A, AAC, OGG, OPUS or FLAC.", "unsupported_format")
    if len(transcript) > 4000:
        raise bad_request("Transcript is too long (max 4000 characters).")
    data = await read_upload(file)
    s = get_settings()
    try:
        import asyncio

        rep, _ = await asyncio.to_thread(analyze, data, s.max_audio_seconds, s.min_sample_seconds)
    except AudioValidationError as e:
        raise AppError(422, e.code, e.message) from e
    rel, enc = storage.save_bytes(user.id, "samples", data, ext)
    sample = VoiceSample(
        profile_id=p.id, owner_id=user.id, file_path=rel, original_filename=(file.filename or "")[:255],
        mime_type=file.content_type or "application/octet-stream", size_bytes=len(data), duration_s=rep.duration_s,
        sample_rate=rep.sample_rate, speech_ratio=rep.speech_ratio, rms_db=rep.rms_db, clipping_ratio=rep.clipping_ratio,
        quality_score=rep.quality_score, quality_issues=rep.issues, transcript=transcript.strip(),
        is_consent_statement=is_consent_statement, encrypted=enc,
    )
    db.add(sample)
    if p.status in ("discarded", "failed"):
        p.status = "draft"
    audit(db, user.id, "voice_sample.upload", "voice_sample", sample.id, request, profile_id=p.id, consent=is_consent_statement)
    db.commit()
    return sample


@router.get("/voice-profiles/{profile_id}/samples", response_model=list[VoiceSampleOut])
def list_samples(profile_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    return db.scalars(select(VoiceSample).where(VoiceSample.profile_id == p.id).order_by(VoiceSample.created_at)).all()


@router.delete("/voice-samples/{sample_id}", status_code=204)
def delete_sample(sample_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(VoiceSample, sample_id)
    if not s or s.owner_id != user.id:
        raise not_found("Voice sample")
    storage.delete(s.file_path)
    audit(db, user.id, "voice_sample.delete", "voice_sample", s.id, request)
    db.delete(s)
    db.commit()


# ---------------------------------------------------------------- consent
@router.post("/voice-profiles/{profile_id}/consent", response_model=ConsentOut, status_code=201)
def give_consent(profile_id: str, body: ConsentIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    level = validate_consent(db, p, body)
    for c in p.consents:  # supersede previous records
        if c.revoked_at is None:
            c.revoked_at = now_utc()
    rec = ConsentRecord(profile_id=p.id, owner_id=user.id, verification_level=level,
                        ip_address=request.client.host if request.client else "", **body.model_dump())
    db.add(rec)
    p.consents.append(rec)
    if p.status == "draft":
        p.status = "consented"
    audit(db, user.id, "consent.record", "voice_profile", p.id, request, speaker_status=body.speaker_status, level=level)
    db.commit()
    return rec


@router.get("/voice-profiles/{profile_id}/consent", response_model=list[ConsentOut])
def list_consent(profile_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    return sorted(p.consents, key=lambda c: c.created_at, reverse=True)


@router.post("/voice-profiles/{profile_id}/consent/revoke", response_model=VoiceProfileOut)
def revoke_consent(profile_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    for c in p.consents:
        if c.revoked_at is None:
            c.revoked_at = now_utc()
    # Revoking consent disables generation immediately and removes the prepared voice.
    storage.delete(p.reference_audio_path)
    p.reference_audio_path = None
    p.provider_voice_ref = None
    p.status = "draft"
    audit(db, user.id, "consent.revoke", "voice_profile", p.id, request)
    db.commit()
    return profile_out(db, p)


# ---------------------------------------------------------------- processing
@router.post("/voice-profiles/{profile_id}/process", response_model=JobOut, status_code=202)
def process(profile_id: str, background: BackgroundTasks, request: Request, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    if active_consent(p) is None:
        raise AppError(403, "consent_required", "Please complete the consent and authorization step first.")
    if not any(not s.is_consent_statement for s in p.samples):
        raise bad_request("Add at least one voice recording before processing.", "no_samples")
    running = db.scalar(select(VoiceProcessingJob).where(VoiceProcessingJob.profile_id == p.id,
                                                         VoiceProcessingJob.status.in_(("queued", "running"))))
    if running:
        return running
    job = VoiceProcessingJob(profile_id=p.id, owner_id=user.id, message="Queued")
    db.add(job)
    p.status = "processing"
    audit(db, user.id, "voice_profile.process", "voice_profile", p.id, request)
    db.commit()
    background.add_task(run_processing_job, job.id)
    return job


@router.get("/processing-jobs/{job_id}", response_model=JobOut)
def job_status(job_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    job = db.get(VoiceProcessingJob, job_id)
    if not job or job.owner_id != user.id:
        raise not_found("Processing job")
    return job


@router.get("/voice-profiles/{profile_id}/jobs/latest", response_model=JobOut | None)
def latest_job(profile_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    return db.scalars(select(VoiceProcessingJob).where(VoiceProcessingJob.profile_id == p.id)
                      .order_by(VoiceProcessingJob.created_at.desc())).first()


@router.post("/voice-profiles/{profile_id}/preview", response_model=AudioOut)
async def preview(profile_id: str, body: PreviewIn, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    if p.status not in ("preview_ready", "approved"):
        raise AppError(409, "not_ready", "This voice has not been processed yet.")
    if body.use_case and body.use_case not in USE_CASES:
        raise bad_request("Unknown use case.")
    if not body.text and not body.use_case:
        prev = latest_preview(db, p.id)
        if prev and storage.exists(prev.file_path):
            return audio_out(user, prev, (p.provider or "test") != "test", p)
    from app.core.errors import ProviderError

    try:
        ga, out = await speak(db, user, body.text or "", profile=p, use_case="personal_talk", language=p.language, preview=True)
    except ProviderError as e:
        raise AppError(503, "provider_unavailable", e.message, retryable=e.retryable) from e
    if body.use_case:
        perm = ensure_permissions(db, p)[body.use_case]
        perm.previewed_at = now_utc()
    db.commit()
    return out


# ---------------------------------------------------------------- permissions
@router.get("/voice-profiles/{profile_id}/permissions", response_model=list[PermissionOut])
def get_permissions(profile_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    perms = ensure_permissions(db, p)
    db.commit()
    return [perms[uc] for uc in USE_CASES]


@router.patch("/voice-profiles/{profile_id}/permissions", response_model=list[PermissionOut])
def patch_permissions(profile_id: str, body: PermissionsPatch, request: Request, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    perms = ensure_permissions(db, p)
    for uc, allowed in body.permissions.items():
        if uc not in perms:
            raise bad_request(f"Unknown use case '{uc}'.")
        if allowed and uc in LOCKED_USE_CASES:
            raise AppError(403, "locked_permission", "Public sharing of generated voices is not available in this version.")
        if allowed and not perms[uc].allowed and uc != "personal_talk" and perms[uc].previewed_at is None:
            raise AppError(409, "preview_required", "Listen to a preview of this use before enabling it.")
        perms[uc].allowed = allowed
    audit(db, user.id, "permissions.update", "voice_profile", p.id, request, changes=body.permissions)
    db.commit()
    return [perms[uc] for uc in USE_CASES]


# ---------------------------------------------------------------- export
@router.get("/voice-profiles/{profile_id}/export-link")
def export_link(profile_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    if not ensure_permissions(db, p)["export_voice_model"].allowed:
        raise forbidden("Export is disabled for this profile. Enable it in Profile Permissions first.")
    db.commit()
    from app.security.auth import create_media_token

    return {"url": f"/api/voice-profiles/{p.id}/export-file?token={create_media_token(user.id, 'export', p.id)}"}


@router.get("/voice-profiles/{profile_id}/export-file")
def export_file(profile_id: str, request: Request, token: str, db: Session = Depends(get_db)):
    from app.security.auth import decode_token

    data = decode_token(token, "media")
    if data.get("kind") != "export" or data.get("rid") != profile_id:
        raise AppError(403, "invalid_link", "This link is not valid.")
    user = db.get(User, data["sub"])
    if user is None:
        raise not_found("Voice profile")
    return export_profile(profile_id, request, db, user)


@router.get("/voice-profiles/{profile_id}/export")
def export_profile(profile_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, profile_id)
    perms = ensure_permissions(db, p)
    if not perms["export_voice_model"].allowed:
        raise forbidden("Export is disabled for this profile. Enable it in Profile Permissions first.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        meta = profile_out(db, p).model_dump(mode="json")
        meta["notice"] = "Authorized private voice profile. AI-generated speech from it must be labelled and never used to impersonate."
        meta["consent"] = [ConsentOut.model_validate(c).model_dump(mode="json") for c in p.consents]
        z.writestr("profile.json", json.dumps(meta, ensure_ascii=False, indent=2))
        if p.reference_audio_path and storage.exists(p.reference_audio_path):
            z.writestr("reference.wav", storage.read_bytes(p.reference_audio_path, p.reference_encrypted))
            z.writestr("reference.txt", p.reference_text or "")
    audit(db, user.id, "voice_profile.export", "voice_profile", p.id, request)
    db.commit()
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="voice-profile-{p.id[:8]}.zip"'})
