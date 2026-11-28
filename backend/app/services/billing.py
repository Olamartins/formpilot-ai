"""Plans, subscriptions, usage tracking and server-side limit enforcement."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Plan, Subscription, UsageRecord

# Seed catalogue. Prices/limits live in the `plans` table afterwards and are
# editable by administrators; the frontend reads them from /api/v1/plans.
DEFAULT_PLANS = [
    dict(code="free", name="Free", price_minor=0, monthly_conversions=3, max_upload_mb=5, sort_order=0,
         features={"google_forms": False, "microsoft_export": True, "history": True, "ai_validation": True,
                   "advanced_recognition": False, "priority": False, "exports": ["json", "docx", "pdf", "csv"],
                   "highlights": ["3 conversions per month", "Basic document processing", "Standard export options", "Files up to 5 MB"]}),
    dict(code="pro", name="Pro", price_minor=5_000_00, monthly_conversions=30, max_upload_mb=15, sort_order=1,
         features={"google_forms": True, "microsoft_export": True, "history": True, "ai_validation": True,
                   "advanced_recognition": True, "priority": False, "exports": ["json", "docx", "pdf", "csv"],
                   "highlights": ["30 conversions per month", "Advanced question recognition", "Google Forms publishing",
                                  "Microsoft Forms-compatible export", "Full conversion history", "AI validation"]}),
    dict(code="business", name="Business", price_minor=15_000_00, monthly_conversions=150, max_upload_mb=15, sort_order=2,
         features={"google_forms": True, "microsoft_export": True, "history": True, "ai_validation": True,
                   "advanced_recognition": True, "priority": True, "exports": ["json", "docx", "pdf", "csv"],
                   "highlights": ["150 conversions per month", "Everything in Pro", "Higher processing limits",
                                  "Priority processing", "Team capabilities (coming soon)"]}),
    dict(code="enterprise", name="Enterprise", price_minor=0, monthly_conversions=100000, max_upload_mb=15, sort_order=3,
         is_custom_pricing=True,
         features={"google_forms": True, "microsoft_export": True, "history": True, "ai_validation": True,
                   "advanced_recognition": True, "priority": True, "exports": ["json", "docx", "pdf", "csv"],
                   "highlights": ["Custom pricing", "Bulk conversion", "Institutional access", "Custom integrations"]}),
]


def seed_plans(db: Session) -> None:
    existing = {p.code for p in db.scalars(select(Plan))}
    for p in DEFAULT_PLANS:
        if p["code"] not in existing:
            db.add(Plan(currency="NGN", interval="monthly", **p))
    db.commit()


def current_period(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return now.strftime("%Y-%m")


def _aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def active_subscription(db: Session, user_id: uuid.UUID) -> Subscription | None:
    sub = db.scalars(
        select(Subscription).where(Subscription.user_id == user_id, Subscription.status == "active")
        .order_by(Subscription.created_at.desc())
    ).first()
    if sub and sub.current_period_end and _aware(sub.current_period_end) < datetime.now(timezone.utc):
        sub.status = "expired"
        db.commit()
        return None
    return sub


def active_plan(db: Session, user_id: uuid.UUID) -> Plan:
    sub = active_subscription(db, user_id)
    code = sub.plan_code if sub else "free"
    plan = db.get(Plan, code) or db.get(Plan, "free")
    if plan is None:
        seed_plans(db)
        plan = db.get(Plan, "free")
    return plan  # type: ignore[return-value]


def usage_this_period(db: Session, user_id: uuid.UUID) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(UsageRecord.quantity), 0)).where(
            UsageRecord.user_id == user_id, UsageRecord.period == current_period(), UsageRecord.kind == "conversion"
        )
    ) or 0


def ensure_can_convert(db: Session, user_id: uuid.UUID) -> Plan:
    plan = active_plan(db, user_id)
    used = usage_this_period(db, user_id)
    if used >= plan.monthly_conversions:
        raise AppError(402, "conversion_limit_reached",
                       f"You have used all {plan.monthly_conversions} conversions on the {plan.name} plan this month. "
                       "Upgrade your plan to continue.", {"used": used, "limit": plan.monthly_conversions})
    return plan


def require_feature(db: Session, user_id: uuid.UUID, feature: str, label: str) -> Plan:
    plan = active_plan(db, user_id)
    if not plan.features.get(feature):
        raise AppError(402, "plan_upgrade_required", f"{label} is available on the Pro plan and above.",
                       {"feature": feature, "plan": plan.code})
    return plan


def record_usage(db: Session, user_id: uuid.UUID, conversion_id: uuid.UUID | None) -> None:
    db.add(UsageRecord(user_id=user_id, conversion_id=conversion_id, kind="conversion", period=current_period()))


def activate_plan(db: Session, user_id: uuid.UUID, plan_code: str, provider: str, reference: str) -> Subscription:
    """Called ONLY after server-side payment verification."""
    now = datetime.now(timezone.utc)
    current = active_subscription(db, user_id)
    if current and current.provider_ref == reference:
        return current  # idempotent (webhook + verify can both arrive)
    start = now
    if current and current.plan_code == plan_code and current.current_period_end:
        start = max(now, _aware(current.current_period_end))  # renewal extends the period
    if current:
        current.status = "cancelled"
    sub = Subscription(user_id=user_id, plan_code=plan_code, status="active", provider=provider,
                       provider_ref=reference, current_period_start=now, current_period_end=start + timedelta(days=30))
    db.add(sub)
    return sub
