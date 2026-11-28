from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Conversion, Document, Form, Integration, Profile, UsageRecord, User
from app.schemas.api import conversion_out, document_out, plan_out, subscription_out
from app.services.billing import active_plan, active_subscription, usage_this_period

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    def count(*where):
        return db.scalar(select(func.count()).select_from(Conversion).where(Conversion.user_id == user.id, *where)) or 0

    docs = db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user.id)) or 0
    plan = active_plan(db, user.id)
    recent_docs = db.scalars(select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc()).limit(5))
    recent_convs = db.execute(select(Conversion, Document).join(Document).where(Conversion.user_id == user.id)
                              .order_by(Conversion.created_at.desc()).limit(5)).all()
    out = []
    for c, d in recent_convs:
        fid = db.scalar(select(Form.id).where(Form.conversion_id == c.id, Form.is_current.is_(True)))
        out.append(conversion_out(c, fid, d))
    integrations = [i.provider for i in db.scalars(select(Integration).where(Integration.user_id == user.id))]
    prof = db.scalar(select(Profile).where(Profile.user_id == user.id))
    return {
        "name": (prof.full_name if prof else "") or user.email.split("@")[0],
        "totals": {"documents": docs, "successful": count(Conversion.status.in_(("completed", "completed_with_warnings"))),
                   "failed": count(Conversion.status == "failed"), "processing": count(Conversion.status.in_(("uploaded", "processing")))},
        "usage": {"used": usage_this_period(db, user.id), "limit": plan.monthly_conversions},
        "plan": plan_out(plan), "subscription": subscription_out(active_subscription(db, user.id)),
        "recent_documents": [document_out(d) for d in recent_docs], "recent_conversions": out,
        "integrations": integrations, "email_verified": user.email_verified,
    }


@router.get("/usage")
def usage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    since = (datetime.now(timezone.utc).replace(day=1) - timedelta(days=31 * 5)).strftime("%Y-%m")
    rows = db.execute(select(UsageRecord.period, func.sum(UsageRecord.quantity)).where(
        UsageRecord.user_id == user.id, UsageRecord.period >= since).group_by(UsageRecord.period)
        .order_by(UsageRecord.period)).all()
    plan = active_plan(db, user.id)
    return {"months": [{"period": p, "conversions": int(n)} for p, n in rows], "limit": plan.monthly_conversions}
