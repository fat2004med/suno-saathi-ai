from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.voice_profiles import _delete_profile
from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.models import (
    AuditLog,
    ConsentRecord,
    Conversation,
    GeneratedAudio,
    MemoryNote,
    OriginalRecording,
    Reminder,
    User,
    VoiceProfile,
    VoiceSample,
)
from app.schemas.models import ConsentOut
from app.security.auth import get_current_user, verify_password
from app.services import storage
from app.services.audit import audit
from app.services.profiles import get_owned_profile

router = APIRouter(prefix="/api/privacy", tags=["privacy"])


def _count(db, model, user):
    return int(db.scalar(select(func.count()).select_from(model).where(model.owner_id == user.id)) or 0)


@router.get("/data")
def data_summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    profiles = db.scalars(select(VoiceProfile).where(VoiceProfile.owner_id == user.id)).all()
    recordings = db.scalars(select(OriginalRecording).where(OriginalRecording.owner_id == user.id)).all()
    return {
        "account": {"email": user.email, "display_name": user.display_name, "created_at": user.created_at},
        "counts": {
            "voice_profiles": len(profiles),
            "voice_samples": _count(db, VoiceSample, user),
            "original_recordings": len(recordings),
            "generated_audio": _count(db, GeneratedAudio, user),
            "conversations": _count(db, Conversation, user),
            "notes": _count(db, MemoryNote, user),
            "reminders": _count(db, Reminder, user),
            "consent_records": _count(db, ConsentRecord, user),
        },
        "storage_bytes": storage.usage_bytes(user.id),
        "voice_profiles": [
            {"id": p.id, "name": p.display_name, "status": p.status, "provider": p.provider,
             "permissions": {x.use_case: x.allowed for x in p.permissions}} for p in profiles
        ],
        "recordings": [{"id": r.id, "title": r.title, "size_bytes": r.size_bytes} for r in recordings],
        "training_consent": bool(user.settings and user.settings.training_consent),
        "retention_policy": "Generated audio is kept 30 days (configurable). Deleted items are removed from storage "
                            "immediately; the local SQLite database keeps no backups unless you make them. See docs/PRIVACY.md.",
    }


@router.get("/consents", response_model=list[ConsentOut])
def consents(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(ConsentRecord).where(ConsentRecord.owner_id == user.id).order_by(ConsentRecord.created_at.desc())).all()


@router.get("/audit-log")
def audit_log(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(AuditLog).where(AuditLog.user_id == user.id).order_by(AuditLog.created_at.desc()).limit(200)).all()
    return [{"action": r.action, "resource_type": r.resource_type, "resource_id": r.resource_id, "created_at": r.created_at} for r in rows]


@router.get("/export")
def export_my_data(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Machine-readable copy of personal data (audio files are downloadable individually)."""
    def rows(model):
        return [{c.name: getattr(r, c.name) for c in model.__table__.columns if c.name not in ("file_path", "password_hash")}
                for r in db.scalars(select(model).where(model.owner_id == user.id)).all()]

    payload = {
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
        "voice_profiles": rows(VoiceProfile),
        "consent_records": rows(ConsentRecord),
        "original_recordings": rows(OriginalRecording),
        "notes": rows(MemoryNote),
        "reminders": rows(Reminder),
        "conversations": [
            {"id": c.id, "title": c.title, "kind": c.kind, "messages": [{"role": m.role, "text": m.text, "at": m.created_at} for m in c.messages]}
            for c in db.scalars(select(Conversation).where(Conversation.owner_id == user.id)).all()
        ],
    }
    from fastapi.encoders import jsonable_encoder

    return JSONResponse(jsonable_encoder(payload), headers={"Content-Disposition": 'attachment; filename="suno-saathi-my-data.json"'})


@router.delete("/recordings/{rid}", status_code=204)
def delete_recording(rid: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = db.get(OriginalRecording, rid)
    if not r or r.owner_id != user.id:
        raise not_found("Recording")
    storage.delete(r.file_path)
    audit(db, user.id, "privacy.delete_recording", "original_recording", rid, request)
    db.delete(r)
    db.commit()


@router.delete("/voice-profiles/{pid}", status_code=204)
async def delete_voice_profile(pid: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_profile(db, user, pid)
    await _delete_profile(db, user, p, request)


@router.delete("/generated-audio", status_code=204)
def delete_generated(request: Request, profile_id: str | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(GeneratedAudio).where(GeneratedAudio.owner_id == user.id)
    if profile_id:
        q = q.where(GeneratedAudio.profile_id == profile_id)
    for ga in db.scalars(q).all():
        storage.delete(ga.file_path)
        db.delete(ga)
    audit(db, user.id, "privacy.delete_generated_audio", "generated_audio", profile_id or "all", request)
    db.commit()


@router.delete("/conversations", status_code=204)
def delete_conversations(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    for c in db.scalars(select(Conversation).where(Conversation.owner_id == user.id)).all():
        db.delete(c)
    audit(db, user.id, "privacy.delete_conversations", "conversation", "all", request)
    db.commit()


class AccountDeleteIn(BaseModel):
    password: str
    confirm: str  # must be "DELETE"


@router.delete("/account", status_code=204)
async def delete_account(body: AccountDeleteIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.confirm != "DELETE" or not verify_password(body.password, user.password_hash):
        raise AppError(400, "confirmation_failed", "Type DELETE and enter your password to delete your account.")
    for p in db.scalars(select(VoiceProfile).where(VoiceProfile.owner_id == user.id)).all():
        await _delete_profile(db, user, p, request)  # also removes provider-side voices
    storage.delete_owner_tree(user.id)
    uid = user.id
    db.execute(delete(AuditLog).where(AuditLog.user_id == uid))
    db.delete(user)
    # minimal, non-personal trace that an account deletion happened
    db.add(AuditLog(user_id=None, action="account.deleted", resource_type="user", resource_id=""))
    db.commit()
