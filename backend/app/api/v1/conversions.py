from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.api.v1.documents import owned_document
from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.models import Conversion, Document, Form, User
from app.schemas.api import ConversionIn, conversion_out
from app.services import conversion as pipeline
from app.services.audit import audit
from app.services.billing import ensure_can_convert, record_usage

router = APIRouter(prefix="/conversions", tags=["conversions"])
STATUSES = ("uploaded", "processing", "completed", "completed_with_warnings", "failed")


def owned_conversion(db: Session, user: User, conversion_id: str) -> Conversion:
    try:
        cid = uuid.UUID(conversion_id)
    except ValueError:
        raise not_found("Conversion")
    c = db.get(Conversion, cid)
    if c is None or c.user_id != user.id:
        raise not_found("Conversion")
    return c


def _current_form_id(db: Session, conv_id) -> uuid.UUID | None:
    return db.scalar(select(Form.id).where(Form.conversion_id == conv_id, Form.is_current.is_(True)))


def run_in_background(tasks: BackgroundTasks, conv_id: uuid.UUID) -> None:
    tasks.add_task(pipeline.run_conversion, conv_id)


@router.post("", status_code=202, dependencies=[Depends(rate_limit("convert", 20))])
def create_conversion(body: ConversionIn, request: Request, tasks: BackgroundTasks,
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = owned_document(db, user, body.document_id)
    if not doc.storage_key:
        raise AppError(410, "file_removed", "The original file is no longer stored. Please upload it again.")
    busy = db.scalar(select(func.count()).select_from(Conversion).where(
        Conversion.document_id == doc.id, Conversion.status == "processing"))
    if busy:
        raise AppError(409, "already_processing", "This document is already being converted.")
    ensure_can_convert(db, user.id)
    conv = Conversion(user_id=user.id, document_id=doc.id, status="uploaded", stage="queued", progress=0)
    db.add(conv)
    db.flush()
    record_usage(db, user.id, conv.id)
    doc.status = "processing"
    audit(db, "conversion.created", user.id, request, "conversion", conv.id)
    db.commit()
    run_in_background(tasks, conv.id)
    return {"conversion": conversion_out(conv, document=doc)}


@router.get("")
def list_conversions(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                     q: str | None = Query(None, max_length=200), status: str | None = Query(None),
                     document_type: str | None = Query(None, max_length=40),
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    base = select(Conversion, Document).join(Document, Document.id == Conversion.document_id).where(Conversion.user_id == user.id)
    if q:
        like = f"%{q}%"
        base = base.where(or_(Conversion.title.ilike(like), Document.original_filename.ilike(like)))
    if status:
        if status not in STATUSES:
            raise AppError(422, "validation_error", "Unknown status filter.")
        base = base.where(Conversion.status == status)
    if document_type:
        base = base.where(Conversion.document_type == document_type)
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.execute(base.order_by(Conversion.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    items = [conversion_out(c, _current_form_id(db, c.id), d) for c, d in rows]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{conversion_id}")
def get_conversion(conversion_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = owned_conversion(db, user, conversion_id)
    return {"conversion": conversion_out(c, _current_form_id(db, c.id), db.get(Document, c.document_id))}


@router.post("/{conversion_id}/retry", status_code=202, dependencies=[Depends(rate_limit("convert", 20))])
def retry_conversion(conversion_id: str, request: Request, tasks: BackgroundTasks,
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = owned_conversion(db, user, conversion_id)
    if c.status != "failed":
        raise AppError(409, "not_retryable", "Only failed conversions can be retried.")
    doc = db.get(Document, c.document_id)
    if not doc or not doc.storage_key:
        raise AppError(410, "file_removed", "The original file is no longer stored. Please upload it again.")
    ensure_can_convert(db, user.id)
    c.status, c.stage, c.progress, c.error_message, c.attempt = "uploaded", "queued", 0, None, c.attempt + 1
    record_usage(db, user.id, c.id)
    audit(db, "conversion.retried", user.id, request, "conversion", c.id)
    db.commit()
    run_in_background(tasks, c.id)
    return {"conversion": conversion_out(c, document=doc)}


@router.delete("/{conversion_id}")
def delete_conversion(conversion_id: str, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = owned_conversion(db, user, conversion_id)
    if c.status == "processing":
        raise AppError(409, "processing", "Wait for processing to finish before deleting.")
    audit(db, "conversion.deleted", user.id, request, "conversion", c.id)
    db.delete(c)
    db.commit()
    return {"ok": True}
