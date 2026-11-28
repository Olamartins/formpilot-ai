from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.document_processing.validation import UploadRejected, validate_upload
from app.models import Document, User
from app.schemas.api import document_out
from app.services.audit import audit
from app.services.billing import active_plan
from app.services.storage import get_storage

router = APIRouter(prefix="/documents", tags=["documents"])


def owned_document(db: Session, user: User, document_id: str) -> Document:
    try:
        did = uuid.UUID(document_id)
    except ValueError:
        raise not_found("Document")
    d = db.get(Document, did)
    if d is None or d.user_id != user.id or d.deleted_at is not None:
        raise not_found("Document")
    return d


@router.post("/upload", status_code=201, dependencies=[Depends(rate_limit("upload", 30))])
async def upload(request: Request, file: UploadFile = File(...), user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    s = get_settings()
    plan = active_plan(db, user.id)
    max_bytes = min(s.max_upload_bytes, plan.max_upload_mb * 1024 * 1024)
    data = await file.read(max_bytes + 1)
    try:
        v = validate_upload(data, file.filename or "document", max_bytes, s.max_pdf_pages)
    except UploadRejected as e:
        detail = {"limit_mb": max_bytes // (1024 * 1024)}
        if e.code == "file_too_large" and plan.max_upload_mb < s.max_upload_mb:
            e.message += f" Your {plan.name} plan allows files up to {plan.max_upload_mb} MB."
        raise AppError(400 if e.code != "file_too_large" else 413, e.code, e.message, detail)
    key = get_storage().put(data, str(user.id), v.file_type)
    doc = Document(user_id=user.id, original_filename=v.safe_filename, file_type=v.file_type, mime_type=v.mime_type,
                   file_size=len(data), sha256=hashlib.sha256(data).hexdigest(), storage_key=key,
                   page_count=v.page_count, status="uploaded")
    db.add(doc)
    db.flush()
    audit(db, "document.uploaded", user.id, request, "document", doc.id, size=len(data), type=v.file_type)
    db.commit()
    return {"document": document_out(doc)}


@router.get("")
def list_documents(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), q: str | None = Query(None, max_length=200),
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    base = select(Document).where(Document.user_id == user.id, Document.deleted_at.is_(None))
    if q:
        base = base.where(Document.original_filename.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.scalars(base.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return {"items": [document_out(d) for d in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/{document_id}")
def get_document(document_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"document": document_out(owned_document(db, user, document_id))}


@router.get("/{document_id}/download")
def download_original(document_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = owned_document(db, user, document_id)
    if not d.storage_key:
        raise AppError(410, "file_removed", "The original file has been removed under your retention settings.")
    return Response(get_storage().get(d.storage_key), media_type=d.mime_type,
                    headers={"Content-Disposition": f'attachment; filename="{d.original_filename}"',
                             "X-Content-Type-Options": "nosniff"})


@router.delete("/{document_id}")
def delete_document(document_id: str, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = owned_document(db, user, document_id)
    if d.storage_key:
        get_storage().delete(d.storage_key)
    audit(db, "document.deleted", user.id, request, "document", d.id)
    db.delete(d)  # cascades conversions, forms, publications
    db.commit()
    return {"ok": True}


def purge_expired_files(db: Session) -> int:
    """Retention policy: remove stored originals older than the user's retention window."""
    from app.models import Profile

    n = 0
    now = datetime.now(timezone.utc)
    rows = db.execute(select(Document, Profile.retention_days).join(Profile, Profile.user_id == Document.user_id)
                      .where(Document.storage_key.is_not(None), Profile.retention_days > 0)).all()
    for d, days in rows:
        created = d.created_at if d.created_at.tzinfo else d.created_at.replace(tzinfo=timezone.utc)
        if (now - created).days >= days:
            get_storage().delete(d.storage_key)
            d.storage_key = None
            n += 1
    db.commit()
    return n
