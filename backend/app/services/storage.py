"""Private file storage. Files live outside any web root and are only served via
short-lived signed media links (see api/media.py)."""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.security.crypto import decrypt_bytes, encrypt_bytes


def _root() -> Path:
    return get_settings().storage_dir.resolve()


def save_bytes(owner_id: str, kind: str, data: bytes, ext: str) -> tuple[str, bool]:
    """Store data and return (relative_path, encrypted)."""
    ext = "".join(c for c in ext.lower() if c.isalnum())[:8] or "bin"
    rel = Path(owner_id) / kind / f"{uuid.uuid4().hex}.{ext}"
    full = _root() / rel
    full.parent.mkdir(parents=True, exist_ok=True)
    payload, encrypted = encrypt_bytes(data)
    tmp = full.with_suffix(full.suffix + ".part")
    tmp.write_bytes(payload)
    os.replace(tmp, full)
    return rel.as_posix(), encrypted


def _safe(rel: str) -> Path:
    full = (_root() / rel).resolve()
    if _root() not in full.parents:
        raise ValueError("Invalid storage path")
    return full


def read_bytes(rel: str, encrypted: bool = False) -> bytes:
    return decrypt_bytes(_safe(rel).read_bytes(), encrypted)


def exists(rel: str) -> bool:
    try:
        return _safe(rel).is_file()
    except ValueError:
        return False


def delete(rel: str | None) -> None:
    if not rel:
        return
    try:
        p = _safe(rel)
        if p.is_file():
            p.unlink()
    except (ValueError, OSError):
        pass


def delete_owner_tree(owner_id: str) -> None:
    import shutil

    p = _root() / owner_id
    if p.is_dir() and _root() in p.resolve().parents:
        shutil.rmtree(p, ignore_errors=True)


def usage_bytes(owner_id: str) -> int:
    p = _root() / owner_id
    if not p.is_dir():
        return 0
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
