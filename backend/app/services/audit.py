from __future__ import annotations

import uuid

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog


def client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()[:64]
    return request.client.host if request.client else None


def audit(db: Session, action: str, user_id: uuid.UUID | None = None, request: Request | None = None,
          target_type: str | None = None, target_id: str | None = None, **details) -> None:
    db.add(AuditLog(user_id=user_id, action=action, target_type=target_type,
                    target_id=str(target_id) if target_id else None, ip_address=client_ip(request), details=details))
