"""Administrator API. Every route requires role=admin (checked server-side).
Never returns document contents or OAuth credentials."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.models import AppSetting, AuditLog, Conversion, Document, Integration, Payment, Plan, Publication, Subscription, User
from app.schemas.api import AdminUserUpdateIn, PlanUpdateIn, SettingIn, iso, plan_out
from app.services.audit import audit
from app.services.billing import activate_plan, active_plan, usage_this_period

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    c = lambda *w: db.scalar(select(func.count()).select_from(Conversion).where(*w)) or 0  # noqa: E731
    ok = ("completed", "completed_with_warnings")
    subs = dict(db.execute(select(Subscription.plan_code, func.count()).where(Subscription.status == "active")
                           .group_by(Subscription.plan_code)).all())
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    subs["free"] = total_users - sum(subs.values())
    revenue = db.execute(select(Payment.currency, func.sum(Payment.amount_minor)).where(Payment.status == "success")
                         .group_by(Payment.currency)).all()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    revenue_month = db.execute(select(Payment.currency, func.sum(Payment.amount_minor)).where(
        Payment.status == "success", Payment.verified_at >= month_start).group_by(Payment.currency)).all()
    ai = db.execute(select(func.coalesce(func.sum(Conversion.input_tokens), 0), func.coalesce(func.sum(Conversion.output_tokens), 0),
                           func.coalesce(func.sum(Conversion.cost_usd), 0.0))).one()
    perf = db.execute(select(Conversion.engine, func.count(), func.avg(Conversion.processing_ms), func.avg(Conversion.overall_confidence))
                      .where(Conversion.status.in_(ok)).group_by(Conversion.engine)).all()
    return {
        "users": {"total": total_users,
                  "active_30d": db.scalar(select(func.count()).select_from(User).where(User.last_login_at >= now - timedelta(days=30))) or 0,
                  "new_7d": db.scalar(select(func.count()).select_from(User).where(User.created_at >= now - timedelta(days=7))) or 0},
        "documents": db.scalar(select(func.count()).select_from(Document)) or 0,
        "conversions": {"total": c(), "successful": c(Conversion.status.in_(ok)), "failed": c(Conversion.status == "failed"),
                        "processing": c(Conversion.status.in_(("uploaded", "processing")))},
        "ai": {"input_tokens": int(ai[0]), "output_tokens": int(ai[1]), "cost_usd": round(float(ai[2]), 4),
               "provider": get_settings().ai_provider},
        "subscriptions": subs,
        "revenue": [{"currency": cur, "amount_minor": int(v or 0)} for cur, v in revenue],
        "revenue_this_month": [{"currency": cur, "amount_minor": int(v or 0)} for cur, v in revenue_month],
        "integration_errors": db.scalar(select(func.count()).select_from(Publication).where(Publication.status == "failed")) or 0,
        "performance": [{"engine": e, "count": n, "avg_ms": round(ms or 0), "avg_confidence": round(cf or 0, 3)} for e, n, ms, cf in perf],
    }


@router.get("/users")
def list_users(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100), q: str | None = Query(None, max_length=200),
               db: Session = Depends(get_db)):
    base = select(User)
    if q:
        base = base.where(User.email.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    users = db.scalars(base.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    items = []
    for u in users:
        plan = active_plan(db, u.id)
        items.append({"id": str(u.id), "email": u.email, "role": u.role, "is_active": u.is_active,
                      "email_verified": u.email_verified, "created_at": iso(u.created_at), "last_login_at": iso(u.last_login_at),
                      "plan": plan.code, "usage": usage_this_period(db, u.id),
                      "conversions": db.scalar(select(func.count()).select_from(Conversion).where(Conversion.user_id == u.id))})
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.patch("/users/{user_id}")
def update_user(user_id: str, body: AdminUserUpdateIn, request: Request, admin: User = Depends(require_admin),
                db: Session = Depends(get_db)):
    try:
        u = db.get(User, uuid.UUID(user_id))
    except ValueError:
        u = None
    if u is None:
        raise not_found("User")
    if u.id == admin.id and (body.role == "user" or body.is_active is False):
        raise AppError(400, "self_lockout", "You cannot remove your own admin access.")
    if body.role is not None:
        u.role = body.role
    if body.is_active is not None:
        u.is_active = body.is_active
        if not body.is_active:
            u.token_version += 1
    if body.plan_code:
        if db.get(Plan, body.plan_code) is None:
            raise not_found("Plan")
        if body.plan_code == "free":
            for s in db.scalars(select(Subscription).where(Subscription.user_id == u.id, Subscription.status == "active")):
                s.status = "cancelled"
        else:
            activate_plan(db, u.id, body.plan_code, "admin", f"admin:{admin.id}:{datetime.now(timezone.utc).timestamp()}")
    audit(db, "admin.user_updated", admin.id, request, "user", u.id, changes=body.model_dump(exclude_none=True))
    db.commit()
    return {"ok": True}


@router.get("/plans")
def admin_plans(db: Session = Depends(get_db)):
    return {"items": [plan_out(p) for p in db.scalars(select(Plan).order_by(Plan.sort_order))]}


@router.patch("/plans/{code}")
def update_plan(code: str, body: PlanUpdateIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = db.get(Plan, code)
    if p is None:
        raise not_found("Plan")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    audit(db, "admin.plan_updated", admin.id, request, "plan", code, changes=body.model_dump(exclude_none=True))
    db.commit()
    return {"plan": plan_out(p)}


@router.get("/errors")
def errors(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    convs = db.execute(select(Conversion.id, Conversion.user_id, Conversion.engine, Conversion.error_message, Conversion.created_at)
                       .where(Conversion.status == "failed").order_by(Conversion.created_at.desc()).limit(limit)).all()
    pubs = db.execute(select(Publication.id, Publication.user_id, Publication.provider, Publication.error_message, Publication.created_at)
                      .where(Publication.status == "failed").order_by(Publication.created_at.desc()).limit(limit)).all()
    integ = db.execute(select(Integration.id, Integration.user_id, Integration.provider, Integration.last_error, Integration.updated_at)
                       .where(Integration.last_error.is_not(None)).limit(limit)).all()
    fmt = lambda kind, rows: [{"kind": kind, "id": str(r[0]), "user_id": str(r[1]), "source": r[2], "message": r[3],  # noqa: E731
                               "at": iso(r[4])} for r in rows]
    items = fmt("conversion", convs) + fmt("publication", pubs) + fmt("integration", integ)
    items.sort(key=lambda x: x["at"] or "", reverse=True)
    return {"items": items[:limit]}


@router.get("/audit-logs")
def audit_logs(limit: int = Query(100, ge=1, le=500), action: str | None = Query(None, max_length=80), db: Session = Depends(get_db)):
    q = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if action:
        q = q.where(AuditLog.action.like(f"{action}%"))
    return {"items": [{"id": str(a.id), "user_id": str(a.user_id) if a.user_id else None, "action": a.action,
                       "target_type": a.target_type, "target_id": a.target_id, "ip": a.ip_address, "details": a.details,
                       "at": iso(a.created_at)} for a in db.scalars(q)]}


EDITABLE_SETTINGS = {"maintenance_banner", "signup_enabled", "default_retention_days"}


@router.get("/settings")
def get_app_settings(db: Session = Depends(get_db)):
    s = get_settings()
    return {
        "editable": {r.key: r.value for r in db.scalars(select(AppSetting))},
        "editable_keys": sorted(EDITABLE_SETTINGS),
        "read_only": {"environment": s.environment, "ai_provider": s.ai_provider, "ai_model": s.anthropic_model,
                      "max_upload_mb": s.max_upload_mb, "max_pdf_pages": s.max_pdf_pages,
                      "google_configured": bool(s.google_client_id), "paystack_configured": bool(s.paystack_secret_key),
                      "email_backend": s.email_backend},
    }


@router.put("/settings/{key}")
def put_setting(key: str, body: SettingIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if key not in EDITABLE_SETTINGS:
        raise AppError(400, "invalid_setting", "This setting cannot be changed here.")
    row = db.get(AppSetting, key) or AppSetting(key=key, value={})
    row.value = body.value
    db.add(row)
    audit(db, "admin.setting_updated", admin.id, request, "setting", key)
    db.commit()
    return {"ok": True}
