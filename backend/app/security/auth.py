"""Password hashing, JWT tokens and the current-user dependency."""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError

_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    # bcrypt only uses the first 72 bytes; pre-hash so long passphrases are safe.
    digest = hashlib.sha256(password.encode("utf-8")).hexdigest().encode()
    return bcrypt.hashpw(digest, bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    digest = hashlib.sha256(password.encode("utf-8")).hexdigest().encode()
    try:
        return bcrypt.checkpw(digest, hashed.encode())
    except ValueError:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def now_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def create_access_token(user_id: str, session_id: str) -> str:
    s = get_settings()
    payload = {
        "sub": user_id,
        "sid": session_id,
        "typ": "access",
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(minutes=s.access_token_minutes),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def create_media_token(user_id: str, kind: str, resource_id: str) -> str:
    """Short-lived signed link for streaming private audio (no public URLs)."""
    s = get_settings()
    payload = {
        "sub": user_id,
        "typ": "media",
        "kind": kind,
        "rid": resource_id,
        "exp": datetime.now(UTC) + timedelta(seconds=s.media_link_seconds),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_token(token: str, expected_type: str) -> dict:
    s = get_settings()
    try:
        data = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.ExpiredSignatureError as e:
        raise AppError(401, "token_expired", "Your session has expired. Please sign in again.") from e
    except jwt.PyJWTError as e:
        raise AppError(401, "invalid_token", "Invalid authentication token.") from e
    if data.get("typ") != expected_type:
        raise AppError(401, "invalid_token", "Wrong token type.")
    return data


def _user_from_token(token: str, db: Session):
    from app.models import DeviceSession, User

    data = decode_token(token, "access")
    sess = db.get(DeviceSession, data.get("sid"))
    if not sess or sess.revoked_at is not None:
        raise AppError(401, "session_revoked", "This session has been signed out.")
    user = db.get(User, data["sub"])
    if not user or not user.is_active:
        raise AppError(401, "invalid_user", "Account not found or disabled.")
    return user


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
):
    if creds is None or creds.scheme.lower() != "bearer":
        raise AppError(401, "not_authenticated", "Please sign in to continue.")
    user = _user_from_token(creds.credentials, db)
    request.state.user_id = user.id
    return user


def user_from_ws_token(token: str, db: Session):
    return _user_from_token(token, db)
