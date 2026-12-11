"""At-rest obfuscation for stored audio.

Audio files are stored outside any web root and served only through
short-lived signed links. If STORAGE_ENCRYPTION_KEY is set (a Fernet key) and the
`cryptography` package is installed, files are additionally encrypted at rest.
"""
from __future__ import annotations

try:  # optional dependency
    from cryptography.fernet import Fernet
except Exception:  # pragma: no cover
    Fernet = None  # type: ignore


def _fernet():
    from app.core.config import get_settings

    key = get_settings().storage_encryption_key.strip()
    if not key:
        return None
    if Fernet is None:
        raise RuntimeError("STORAGE_ENCRYPTION_KEY is set but the 'cryptography' package is not installed.")
    return Fernet(key.encode())


def encrypt_bytes(data: bytes) -> tuple[bytes, bool]:
    f = _fernet()
    if f is None:
        return data, False
    return f.encrypt(data), True


def decrypt_bytes(data: bytes, encrypted: bool) -> bytes:
    if not encrypted:
        return data
    f = _fernet()
    if f is None:
        raise RuntimeError("File is encrypted but STORAGE_ENCRYPTION_KEY is not configured.")
    return f.decrypt(data)
