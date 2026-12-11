from __future__ import annotations

import logging
import secrets
import smtplib
from datetime import timedelta
from email.message import EmailMessage

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.models import DeviceSession, User, UserSettings
from app.schemas.models import (
    ChangePasswordIn,
    LoginIn,
    PasswordResetConfirmIn,
    PasswordResetRequestIn,
    RefreshIn,
    RegisterIn,
    SessionOut,
    SettingsIn,
    SettingsOut,
    TokenOut,
    UserOut,
    UserUpdateIn,
)
from app.security.auth import (
    create_access_token,
    decode_token,
    get_current_user,
    hash_password,
    hash_token,
    new_refresh_token,
    now_utc,
    verify_password,
)
from app.services.audit import audit

router = APIRouter(prefix="/api/auth", tags=["auth"])
me_router = APIRouter(prefix="/api/users", tags=["users"])
log = logging.getLogger("suno.auth")


def _strong(pw: str) -> None:
    try:
        RegisterIn.strong(pw)
    except ValueError as e:
        raise AppError(400, "weak_password", str(e)) from e


def _issue(db: Session, user: User, device_name: str) -> TokenOut:
    s = get_settings()
    refresh = new_refresh_token()
    sess = DeviceSession(
        user_id=user.id,
        refresh_token_hash=hash_token(refresh),
        device_name=device_name[:120],
        expires_at=now_utc() + timedelta(days=s.refresh_token_days),
    )
    db.add(sess)
    db.flush()
    access = create_access_token(user.id, sess.id)
    db.commit()
    return TokenOut(access_token=access, refresh_token=refresh, expires_in=s.access_token_minutes * 60, user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise AppError(409, "email_taken", "An account with this email already exists. Please sign in.")
    user = User(email=email, password_hash=hash_password(body.password), display_name=body.display_name.strip())
    user.settings = UserSettings(preferred_language=body.preferred_language)
    db.add(user)
    db.flush()
    audit(db, user.id, "auth.register", "user", user.id, request)
    return _issue(db, user, body.device_name)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower().strip()))
    if not user or not verify_password(body.password, user.password_hash) or not user.is_active:
        raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
    audit(db, user.id, "auth.login", "user", user.id, request)
    return _issue(db, user, body.device_name)


@router.post("/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    sess = db.scalar(select(DeviceSession).where(DeviceSession.refresh_token_hash == hash_token(body.refresh_token)))
    if not sess or sess.revoked_at is not None or sess.expires_at < now_utc():
        raise AppError(401, "session_expired", "Your session has expired. Please sign in again.")
    user = db.get(User, sess.user_id)
    if not user or not user.is_active:
        raise AppError(401, "invalid_user", "Account not found or disabled.")
    # rotate refresh token
    new_rt = new_refresh_token()
    sess.refresh_token_hash = hash_token(new_rt)
    sess.last_used_at = now_utc()
    s = get_settings()
    access = create_access_token(user.id, sess.id)
    db.commit()
    return TokenOut(access_token=access, refresh_token=new_rt, expires_in=s.access_token_minutes * 60, user=UserOut.model_validate(user))


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    token = request.headers.get("authorization", "").split(" ", 1)[-1]
    sid = decode_token(token, "access").get("sid")
    sess = db.get(DeviceSession, sid)
    if sess:
        sess.revoked_at = now_utc()
    audit(db, user.id, "auth.logout", "session", sid or "", request)
    db.commit()


def _send_reset_email(to: str, code: str) -> bool:
    s = get_settings()
    if not s.smtp_host:
        return False
    msg = EmailMessage()
    msg["Subject"] = "Suno Saathi AI password reset code"
    msg["From"] = s.smtp_from or s.smtp_user
    msg["To"] = to
    msg.set_content(f"Your password reset code is: {code}\nIt expires in 30 minutes. If you did not ask for this, ignore this email.")
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
            smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError):
        log.exception("could not send reset email")
        return False


@router.post("/password-reset/request")
def password_reset_request(body: PasswordResetRequestIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower().strip()))
    response = {"message": "If this email is registered, a reset code has been sent."}
    if not user:
        return response
    code = secrets.token_urlsafe(9)
    user.reset_token_hash = hash_token(code)
    user.reset_token_expires = now_utc() + timedelta(minutes=30)
    audit(db, user.id, "auth.password_reset_requested", "user", user.id, request)
    db.commit()
    sent = _send_reset_email(user.email, code)
    if not sent and get_settings().environment != "production":
        # Local development without email: show the code in the console and app.
        log.warning("PASSWORD RESET CODE for %s: %s", user.email, code)
        response["dev_reset_code"] = code
        response["message"] = "Email is not configured on this server (development mode). Use the code shown."
    return response


@router.post("/password-reset/confirm")
def password_reset_confirm(body: PasswordResetConfirmIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.reset_token_hash == hash_token(body.token)))
    if not user or not user.reset_token_expires or user.reset_token_expires < now_utc():
        raise AppError(400, "invalid_reset_code", "The reset code is invalid or has expired.")
    _strong(body.new_password)
    user.password_hash = hash_password(body.new_password)
    user.reset_token_hash = None
    user.reset_token_expires = None
    for sess in db.scalars(select(DeviceSession).where(DeviceSession.user_id == user.id)).all():
        sess.revoked_at = sess.revoked_at or now_utc()
    audit(db, user.id, "auth.password_reset", "user", user.id, request)
    db.commit()
    return {"message": "Password updated. Please sign in."}


# ---------------------------------------------------------------- profile & settings
@me_router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@me_router.patch("/me", response_model=UserOut)
def update_me(body: UserUpdateIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.display_name:
        user.display_name = body.display_name.strip()
    db.commit()
    return user


@me_router.post("/me/password")
def change_password(body: ChangePasswordIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not verify_password(body.current_password, user.password_hash):
        raise AppError(400, "wrong_password", "Current password is incorrect.")
    _strong(body.new_password)
    user.password_hash = hash_password(body.new_password)
    audit(db, user.id, "auth.password_changed", "user", user.id, request)
    db.commit()
    return {"message": "Password changed."}


@me_router.get("/me/settings", response_model=SettingsOut)
def get_settings_(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.settings is None:
        user.settings = UserSettings()
        db.commit()
    return user.settings


@me_router.patch("/me/settings", response_model=SettingsOut)
def patch_settings(body: SettingsIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    st = user.settings or UserSettings(user_id=user.id)
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(st, k, v)
    if "training_consent" in changes:
        audit(db, user.id, "privacy.training_consent", "user", user.id, request, value=changes["training_consent"])
    db.commit()
    return st


@me_router.get("/me/sessions", response_model=list[SessionOut])
def sessions(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    token = request.headers.get("authorization", "").split(" ", 1)[-1]
    sid = decode_token(token, "access").get("sid")
    rows = db.scalars(select(DeviceSession).where(DeviceSession.user_id == user.id, DeviceSession.revoked_at.is_(None))
                      .order_by(DeviceSession.last_used_at.desc())).all()
    out = []
    for r in rows:
        o = SessionOut.model_validate(r)
        o.current = r.id == sid
        out.append(o)
    return out


@me_router.delete("/me/sessions/{session_id}", status_code=204)
def revoke_session(session_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    sess = db.get(DeviceSession, session_id)
    if not sess or sess.user_id != user.id:
        raise not_found("Session")
    sess.revoked_at = now_utc()
    audit(db, user.id, "auth.session_revoked", "session", session_id, request)
    db.commit()
