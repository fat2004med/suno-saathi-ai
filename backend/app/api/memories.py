"""Apno Se Baat — Original Voice Memories (Mode A) and memory notes.

Original recordings are stored exactly as uploaded and are always labelled
"Original recording" — they are never mixed with AI-generated audio."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import read_upload
from app.core.database import get_db
from app.core.errors import AppError, bad_request, not_found
from app.models import MemoryNote, OriginalRecording, User
from app.schemas.models import NoteIn, NoteOut, RecordingOut, RecordingUpdate
from app.security.auth import get_current_user
from app.services import storage
from app.services.audit import audit
from app.services.profiles import get_owned_profile
from app.voice.audio_analysis import ALLOWED_EXTENSIONS, AudioValidationError, decode_to_mono, extension_of

router = APIRouter(prefix="/api", tags=["memories"])


def _rec_out(db: Session, r: OriginalRecording) -> RecordingOut:
    o = RecordingOut.model_validate(r)
    o.notes = [NoteOut.model_validate(n) for n in db.scalars(select(MemoryNote).where(MemoryNote.recording_id == r.id)).all()]
    return o


def _owned_rec(db, user, rid) -> OriginalRecording:
    r = db.get(OriginalRecording, rid)
    if not r or r.owner_id != user.id:
        raise not_found("Recording")
    return r


@router.post("/memories", response_model=RecordingOut, status_code=201)
async def upload_memory(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=160),
    description: str = Form(default="", max_length=4000),
    recorded_on: date | None = Form(default=None),
    profile_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ext = extension_of(file.filename or "")
    if ext not in ALLOWED_EXTENSIONS:
        raise bad_request(f"Unsupported format '.{ext}'.", "unsupported_format")
    if profile_id:
        get_owned_profile(db, user, profile_id)
    data = await read_upload(file, 50 * 1024 * 1024)
    try:
        import asyncio

        x, sr, _ = await asyncio.to_thread(decode_to_mono, data, 8000, 4 * 3600)
    except AudioValidationError as e:
        raise AppError(422, e.code, e.message) from e
    rel, enc = storage.save_bytes(user.id, "memories", data, ext)
    r = OriginalRecording(owner_id=user.id, profile_id=profile_id or None, title=title.strip(), description=description,
                          recorded_on=recorded_on, file_path=rel, mime_type=file.content_type or "audio/mp4",
                          original_filename=(file.filename or "")[:255], size_bytes=len(data),
                          duration_s=round(x.size / sr, 2), encrypted=enc)
    db.add(r)
    db.flush()
    audit(db, user.id, "memory.upload", "original_recording", r.id, request)
    db.commit()
    return _rec_out(db, r)


@router.get("/memories", response_model=list[RecordingOut])
def list_memories(q: str | None = Query(None, max_length=100), profile_id: str | None = None,
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(OriginalRecording).where(OriginalRecording.owner_id == user.id)
    if profile_id:
        stmt = stmt.where(OriginalRecording.profile_id == profile_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(OriginalRecording.title.ilike(like), OriginalRecording.description.ilike(like)))
    rows = db.scalars(stmt.order_by(OriginalRecording.recorded_on.desc().nullslast(), OriginalRecording.created_at.desc())).all()
    return [_rec_out(db, r) for r in rows]


@router.get("/memories/{rid}", response_model=RecordingOut)
def get_memory(rid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _rec_out(db, _owned_rec(db, user, rid))


@router.patch("/memories/{rid}", response_model=RecordingOut)
def update_memory(rid: str, body: RecordingUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = _owned_rec(db, user, rid)
    data = body.model_dump(exclude_unset=True)
    if data.get("profile_id"):
        get_owned_profile(db, user, data["profile_id"])
    for k, v in data.items():
        setattr(r, k, v)
    db.commit()
    return _rec_out(db, r)


@router.delete("/memories/{rid}", status_code=204)
def delete_memory(rid: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = _owned_rec(db, user, rid)
    storage.delete(r.file_path)
    audit(db, user.id, "memory.delete", "original_recording", r.id, request)
    db.delete(r)
    db.commit()


# ---------------------------------------------------------------- notes
@router.post("/notes", response_model=NoteOut, status_code=201)
def create_note(body: NoteIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.profile_id:
        get_owned_profile(db, user, body.profile_id)
    if body.recording_id:
        _owned_rec(db, user, body.recording_id)
    n = MemoryNote(owner_id=user.id, **body.model_dump())
    n.title = n.title or body.content[:60]
    db.add(n)
    db.commit()
    return n


@router.get("/notes", response_model=list[NoteOut])
def list_notes(profile_id: str | None = None, recording_id: str | None = None, q: str | None = Query(None, max_length=100),
               db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(MemoryNote).where(MemoryNote.owner_id == user.id)
    if profile_id:
        stmt = stmt.where(MemoryNote.profile_id == profile_id)
    if recording_id:
        stmt = stmt.where(MemoryNote.recording_id == recording_id)
    if q:
        stmt = stmt.where(or_(MemoryNote.content.ilike(f"%{q}%"), MemoryNote.title.ilike(f"%{q}%")))
    return db.scalars(stmt.order_by(MemoryNote.created_at.desc())).all()


@router.patch("/notes/{nid}", response_model=NoteOut)
def update_note(nid: str, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    n = db.get(MemoryNote, nid)
    if not n or n.owner_id != user.id:
        raise not_found("Note")
    n.content = body.content
    n.title = body.title or body.content[:60]
    db.commit()
    return n


@router.delete("/notes/{nid}", status_code=204)
def delete_note(nid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    n = db.get(MemoryNote, nid)
    if not n or n.owner_id != user.id:
        raise not_found("Note")
    db.delete(n)
    db.commit()
