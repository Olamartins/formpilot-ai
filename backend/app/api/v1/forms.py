from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.validator import validate_form
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.integrations.exporters import EXPORTERS
from app.models import Conversion, Form, Publication, User
from app.schemas.api import conversion_out, publication_out
from app.schemas.form_schema import FormSchema, upgrade_schema
from app.services.audit import audit
from app.services.conversion import save_form_version

router = APIRouter(prefix="/forms", tags=["forms"])


def owned_form(db: Session, user: User, form_id: str) -> Form:
    try:
        fid = uuid.UUID(form_id)
    except ValueError:
        raise not_found("Form")
    f = db.get(Form, fid)
    if f is None or f.user_id != user.id:
        raise not_found("Form")
    return f


def load_schema(f: Form) -> FormSchema:
    return FormSchema.model_validate(upgrade_schema(f.schema_json))


def form_out(db: Session, f: Form) -> dict:
    conv = db.get(Conversion, f.conversion_id)
    versions = db.execute(select(Form.id, Form.version, Form.created_at).where(Form.conversion_id == f.conversion_id)
                          .order_by(Form.version)).all()
    pubs = db.scalars(select(Publication).where(Publication.form_id.in_([v[0] for v in versions]))
                      .order_by(Publication.created_at.desc()))
    return {
        "id": str(f.id), "conversion_id": str(f.conversion_id), "version": f.version, "is_current": f.is_current,
        "schema_version": f.schema_version, "title": f.title, "schema": f.schema_json,
        "created_at": f.created_at.isoformat(),
        "versions": [{"id": str(i), "version": v, "created_at": c.isoformat()} for i, v, c in versions],
        "conversion": conversion_out(conv, f.id) if conv else None,
        "publications": [publication_out(p) for p in pubs],
    }


@router.get("/{form_id}")
def get_form(form_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"form": form_out(db, owned_form(db, user, form_id))}


@router.put("/{form_id}")
def update_form(form_id: str, request: Request, schema: dict = Body(...), user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    """Save an edited schema as a new form version (history is preserved)."""
    f = owned_form(db, user, form_id)
    try:
        form = FormSchema.model_validate(schema)
    except ValidationError as e:
        raise AppError(422, "invalid_schema", "The form does not match the universal form schema.",
                       [{"loc": list(x["loc"]), "message": x["msg"]} for x in e.errors()[:20]])
    # Recompute validation warnings from scratch on every save.
    for s_q in [q for s in form.sections for q in s.questions]:
        s_q.warnings = [w for w in s_q.warnings if w.code.value == "ambiguous_type"]
    form.warnings = []
    report = validate_form(form, get_settings().low_confidence_threshold)
    if not report.passed:
        raise AppError(422, "invalid_form", " ".join(report.errors))
    conv = db.get(Conversion, f.conversion_id)
    new = save_form_version(db, conv, form)
    conv.title, conv.question_count, conv.section_count = form.title, report.question_count, report.section_count
    conv.type_breakdown, conv.overall_confidence = report.type_breakdown, report.overall_confidence
    conv.warnings = [w.model_dump(mode="json") for w in form.warnings]
    conv.status = "completed_with_warnings" if report.warning_count else "completed"
    audit(db, "form.updated", user.id, request, "form", new.id, version=new.version)
    db.commit()
    return {"form": form_out(db, new)}


def _filename(title: str, ext: str, suffix: str = "") -> str:
    base = re.sub(r"[^A-Za-z0-9 _\-]+", "", title).strip().replace(" ", "_")[:80] or "form"
    return f"{base}{suffix}.{ext}"


@router.get("/{form_id}/export")
def export_form(form_id: str, request: Request, format: str = Query("json", pattern="^(json|csv|docx|pdf|microsoft)$"),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    f = owned_form(db, user, form_id)
    fn, media, ext = EXPORTERS[format]
    data = fn(load_schema(f))
    if format == "microsoft":
        db.add(Publication(user_id=user.id, form_id=f.id, provider="microsoft_quick_import", status="exported"))
    audit(db, "form.exported", user.id, request, "form", f.id, format=format)
    db.commit()
    name = _filename(f.title, ext, "_MicrosoftForms" if format == "microsoft" else "")
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"',
                                                     "X-Content-Type-Options": "nosniff"})
