from __future__ import annotations

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog


def audit(
    db: Session,
    user_id: str | None,
    action: str,
    resource_type: str = "",
    resource_id: str = "",
    request: Request | None = None,
    **detail,
) -> None:
    ip = request.client.host if request is not None and request.client else ""
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
            ip_address=ip,
        )
    )
