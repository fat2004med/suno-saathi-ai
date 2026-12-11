from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.intent import parse_reminder
from app.core.database import get_db
from app.core.errors import not_found
from app.models import Notification, Reminder, User
from app.schemas.models import ReminderIn, ReminderOut, ReminderPatch
from app.security.auth import get_current_user, now_utc
from app.services.profiles import get_owned_profile

router = APIRouter(prefix="/api/reminders", tags=["reminders"])


def _owned(db, user, rid) -> Reminder:
    r = db.get(Reminder, rid)
    if not r or r.owner_id != user.id:
        raise not_found("Reminder")
    return r


def _naive(dt: datetime) -> datetime:
    # Reminders are stored as the phone's local wall-clock time.
    return dt.replace(tzinfo=None)


@router.post("", response_model=ReminderOut, status_code=201)
def create(body: ReminderIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.client_id:  # idempotent sync from the phone
        existing = db.scalar(select(Reminder).where(Reminder.owner_id == user.id, Reminder.client_id == body.client_id))
        if existing:
            return existing
    if body.voice_profile_id:
        get_owned_profile(db, user, body.voice_profile_id)
    r = Reminder(owner_id=user.id, **body.model_dump())
    r.due_at = _naive(body.due_at)
    db.add(r)
    db.flush()
    db.add(Notification(owner_id=user.id, reminder_id=r.id, title=r.title, body=r.notes, scheduled_for=r.due_at))
    db.commit()
    return r


@router.get("", response_model=list[ReminderOut])
def list_(include_completed: bool = False, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(Reminder).where(Reminder.owner_id == user.id)
    if not include_completed:
        q = q.where(Reminder.completed.is_(False))
    return db.scalars(q.order_by(Reminder.due_at)).all()


@router.get("/parse")
def parse(text: str = Query(..., min_length=1, max_length=500), client_now: datetime | None = None,
          user: User = Depends(get_current_user)):
    return parse_reminder(text, _naive(client_now) if client_now else datetime.now())


@router.patch("/{rid}", response_model=ReminderOut)
def patch(rid: str, body: ReminderPatch, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = _owned(db, user, rid)
    data = body.model_dump(exclude_unset=True)
    if data.get("voice_profile_id"):
        get_owned_profile(db, user, data["voice_profile_id"])
    if "due_at" in data and data["due_at"] is not None:
        data["due_at"] = _naive(data["due_at"])
    for k, v in data.items():
        setattr(r, k, v)
    if "completed" in data:
        r.completed_at = now_utc() if r.completed else None
    db.commit()
    return r


@router.delete("/{rid}", status_code=204)
def delete(rid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = _owned(db, user, rid)
    db.delete(r)
    db.commit()
