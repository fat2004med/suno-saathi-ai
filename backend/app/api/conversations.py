from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import read_upload
from app.core.database import get_db
from app.core.errors import AppError, bad_request, not_found
from app.models import Conversation, ConversationMessage, ConversationProfile, GeneratedAudio, User, VoiceProfile
from app.schemas.models import ConversationDetail, ConversationIn, ConversationOut, MessageIn, MessageOut, TurnOut
from app.security.auth import get_current_user, now_utc
from app.conversations.engine import handle_turn
from app.services import storage
from app.services.audit import audit
from app.services.profiles import get_owned_profile, require_use_allowed
from app.speech.stt import get_stt
from app.voice.audio_analysis import ALLOWED_EXTENSIONS, extension_of

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _owned(db: Session, user: User, cid: str) -> Conversation:
    c = db.get(Conversation, cid)
    if not c or c.owner_id != user.id:
        raise not_found("Conversation")
    return c


def _out(db: Session, c: Conversation, detail: bool = False):
    cls = ConversationDetail if detail else ConversationOut
    o = cls.model_validate(c, from_attributes=True) if not detail else ConversationDetail(
        **ConversationOut.model_validate(c).model_dump(), messages=[MessageOut.model_validate(m) for m in c.messages]
    )
    if c.profile_links:
        pid = c.profile_links[0].profile_id
        p = db.get(VoiceProfile, pid)
        o.profile_id = pid
        o.profile_name = p.display_name if p else None
    last = c.messages[-1].text if c.messages else None
    o.last_message = last[:120] if last else None
    return o


@router.post("", response_model=ConversationOut, status_code=201)
def create(body: ConversationIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lang = body.language or user.settings.preferred_language
    c = Conversation(owner_id=user.id, kind=body.kind, title=body.title or "New conversation", language=lang,
                     store_history=user.settings.save_conversations)
    if body.kind == "personal_talk":
        if not body.profile_id:
            raise bad_request("Choose a voice profile for Personal Talk.")
        p = get_owned_profile(db, user, body.profile_id)
        require_use_allowed(p, "personal_talk")
        c.language = body.language or p.language
        c.title = body.title or f"Personal Talk — {p.display_name}"
        db.add(c)
        db.flush()
        c.profile_links.append(ConversationProfile(conversation_id=c.id, profile_id=p.id))
        audit(db, user.id, "personal_talk.start", "voice_profile", p.id, request)
    else:
        db.add(c)
    db.commit()
    return _out(db, c)


@router.get("", response_model=list[ConversationOut])
def list_(kind: str | None = None, profile_id: str | None = None, limit: int = Query(50, le=200),
          db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(Conversation).where(Conversation.owner_id == user.id)
    if kind:
        q = q.where(Conversation.kind == kind)
    if profile_id:
        q = q.join(ConversationProfile).where(ConversationProfile.profile_id == profile_id)
    rows = db.scalars(q.order_by(Conversation.updated_at.desc()).limit(limit)).all()
    return [_out(db, c) for c in rows]


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_(conversation_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _out(db, _owned(db, user, conversation_id), detail=True)


@router.post("/{conversation_id}/messages", response_model=TurnOut)
async def send_message(conversation_id: str, body: MessageIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = _owned(db, user, conversation_id)
    if c.ended_at is not None:
        raise AppError(409, "conversation_ended", "This conversation has ended. Start a new one.")
    return await handle_turn(db, user, c, body.text.strip(), want_audio=body.want_audio, client_now=body.client_now)


@router.post("/{conversation_id}/audio", response_model=TurnOut)
async def send_audio(conversation_id: str, file: UploadFile = File(...), want_audio: bool = Form(True),
                     db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Voice turn: speech-to-text on the server, then the normal text pipeline."""
    c = _owned(db, user, conversation_id)
    if extension_of(file.filename or "") not in ALLOWED_EXTENSIONS:
        raise bad_request("Unsupported audio format.", "unsupported_format")
    data = await read_upload(file, 10 * 1024 * 1024)
    from app.core.errors import ProviderError

    try:
        tr = await get_stt().transcribe(data, file.filename or "audio.m4a", c.language)
    except ProviderError as e:
        raise AppError(503, "stt_unavailable", e.message, retryable=e.retryable) from e
    if not tr.text:
        raise AppError(422, "no_speech", "I couldn't hear any speech. Please try again closer to the microphone.")
    turn = await handle_turn(db, user, c, tr.text, want_audio=want_audio)
    turn.transcript = tr.text
    return turn


@router.post("/{conversation_id}/end", response_model=ConversationOut)
def end(conversation_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = _owned(db, user, conversation_id)
    c.ended_at = c.ended_at or now_utc()
    db.commit()
    return _out(db, c)


@router.delete("/{conversation_id}", status_code=204)
def delete(conversation_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = _owned(db, user, conversation_id)
    ids = [m.audio_id for m in c.messages if m.audio_id]
    for ga in db.scalars(select(GeneratedAudio).where(GeneratedAudio.id.in_(ids))).all() if ids else []:
        storage.delete(ga.file_path)
        db.delete(ga)
    audit(db, user.id, "conversation.delete", "conversation", c.id, request)
    db.delete(c)
    db.commit()


@router.delete("/{conversation_id}/messages", status_code=204)
def clear(conversation_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = _owned(db, user, conversation_id)
    for m in list(c.messages):
        db.delete(m)
    db.commit()


_ = ConversationMessage  # imported for type references in docs
