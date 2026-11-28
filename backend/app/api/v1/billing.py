from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.integrations.payments import PaymentError, PaystackProvider, get_payment_provider
from app.models import Payment, Plan, User
from app.schemas.api import CheckoutIn, VerifyPaymentIn, payment_out, plan_out, subscription_out
from app.services.audit import audit
from app.services.billing import activate_plan, active_plan, active_subscription, usage_this_period

log = logging.getLogger(__name__)
router = APIRouter(tags=["billing"])


@router.get("/plans")
def list_plans(db: Session = Depends(get_db)):
    rows = db.scalars(select(Plan).where(Plan.is_public.is_(True)).order_by(Plan.sort_order))
    return {"items": [plan_out(p) for p in rows], "payments_enabled": PaystackProvider().configured(),
            "payments_test_mode": PaystackProvider().test_mode}


@router.get("/subscriptions")
def my_subscription(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plan = active_plan(db, user.id)
    sub = active_subscription(db, user.id)
    return {"plan": plan_out(plan), "subscription": subscription_out(sub),
            "usage": {"used": usage_this_period(db, user.id), "limit": plan.monthly_conversions}}


@router.post("/subscriptions/checkout", dependencies=[Depends(rate_limit("checkout", 10))])
def checkout(body: CheckoutIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plan = db.get(Plan, body.plan_code)
    if plan is None or not plan.is_public:
        raise AppError(404, "not_found", "Plan not found.")
    if plan.is_custom_pricing:
        raise AppError(400, "contact_sales", "Enterprise plans are arranged with our sales team.")
    if plan.price_minor <= 0:
        raise AppError(400, "free_plan", "The Free plan does not require payment. Cancel your subscription to downgrade.")
    provider = get_payment_provider(plan.currency)
    s = get_settings()
    try:
        session = provider.initialize(user.email, plan.price_minor, plan.currency,
                                      f"{s.frontend_url}/dashboard/billing/callback",
                                      {"user_id": str(user.id), "plan_code": plan.code})
    except PaymentError as e:
        raise AppError(503, "payments_unavailable", e.message)
    db.add(Payment(user_id=user.id, plan_code=plan.code, provider=provider.name, reference=session.reference,
                   amount_minor=plan.price_minor, currency=plan.currency, status="pending"))
    audit(db, "billing.checkout_started", user.id, request, plan=plan.code, reference=session.reference)
    db.commit()
    return {"authorization_url": session.authorization_url, "reference": session.reference}


def _settle(db: Session, payment: Payment, verified_status: str, amount: int, currency: str, raw: dict) -> None:
    """Apply a server-verified result. Grants access only on an exact amount/currency match."""
    if payment.status == "success":
        return
    payment.provider_payload = {k: raw.get(k) for k in ("id", "status", "gateway_response", "channel", "paid_at", "amount", "currency")}
    if verified_status == "success":
        if amount != payment.amount_minor or currency != payment.currency:
            payment.status = "failed"
            log.warning("payment %s amount/currency mismatch", payment.reference)
            return
        payment.status = "success"
        payment.verified_at = datetime.now(timezone.utc)
        activate_plan(db, payment.user_id, payment.plan_code, payment.provider, payment.reference)
        audit(db, "billing.payment_succeeded", payment.user_id, None, "payment", payment.id, plan=payment.plan_code)
    elif verified_status in ("failed", "abandoned"):
        payment.status = verified_status


@router.post("/subscriptions/verify", dependencies=[Depends(rate_limit("checkout", 20))])
def verify_payment(body: VerifyPaymentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    payment = db.scalar(select(Payment).where(Payment.reference == body.reference, Payment.user_id == user.id))
    if payment is None:
        raise AppError(404, "not_found", "Payment not found.")
    if payment.status != "success":
        try:
            v = get_payment_provider(payment.currency).verify(payment.reference)
        except PaymentError as e:
            raise AppError(503, "payments_unavailable", e.message)
        _settle(db, payment, v.status, v.amount_minor, v.currency, v.raw)
        db.commit()
    return {"payment": payment_out(payment), "subscription": subscription_out(active_subscription(db, user.id))}


@router.post("/subscriptions/webhook", include_in_schema=True)
async def paystack_webhook(request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    provider = PaystackProvider()
    if not provider.verify_webhook(body, request.headers.get("x-paystack-signature")):
        raise AppError(401, "invalid_signature", "Invalid webhook signature.")
    try:
        event = json.loads(body)
    except json.JSONDecodeError:
        raise AppError(400, "invalid_payload", "Invalid JSON.")
    data = event.get("data") or {}
    if event.get("event") == "charge.success":
        payment = db.scalar(select(Payment).where(Payment.reference == data.get("reference")))
        if payment is not None:
            # Defence in depth: re-verify with the Paystack API before granting access.
            try:
                v = provider.verify(payment.reference)
                _settle(db, payment, v.status, v.amount_minor, v.currency, v.raw)
            except PaymentError:
                log.warning("webhook verify failed for %s; will rely on client verify", payment.reference)
            db.commit()
    return {"ok": True}


@router.post("/subscriptions/cancel")
def cancel(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sub = active_subscription(db, user.id)
    if sub is None:
        raise AppError(400, "no_subscription", "You are on the Free plan.")
    sub.cancel_at_period_end = True  # access continues until the paid period ends, then reverts to Free
    audit(db, "billing.cancel_requested", user.id, request, "subscription", sub.id)
    db.commit()
    return {"subscription": subscription_out(sub)}


@router.post("/subscriptions/resume")
def resume(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sub = active_subscription(db, user.id)
    if sub is None:
        raise AppError(400, "no_subscription", "No active subscription.")
    sub.cancel_at_period_end = False
    db.commit()
    return {"subscription": subscription_out(sub)}


@router.get("/payments/history")
def payment_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Payment).where(Payment.user_id == user.id).order_by(Payment.created_at.desc()).limit(100))
    return {"items": [payment_out(p) for p in rows]}
