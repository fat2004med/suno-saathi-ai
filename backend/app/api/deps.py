from __future__ import annotations

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.errors import AppError


async def read_upload(file: UploadFile, max_bytes: int | None = None) -> bytes:
    """Read an upload with a hard size cap (never loads more than the limit)."""
    limit = max_bytes or get_settings().max_upload_bytes
    chunks, total = [], 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise AppError(413, "file_too_large", f"File is larger than the {limit // (1024 * 1024)} MB limit.")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise AppError(400, "empty_file", "The uploaded file is empty.")
    return data
