"""Request bodies and response serialisers for the REST API."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import Conversion, Document, Integration, Payment, Plan, Profile, Publication, Subscription, User


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _password_ok(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if v.isdigit() or v.isalpha():
        raise ValueError("Password must contain letters and numbers.")
    return v


class RegisterIn(_In):
    email: EmailStr
    password: str = Field(max_length=128)
    full_name: str = Field(default="", max_length=200)
    accept_terms: bool

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        return _password_ok(v)

    @field_validator("accept_terms")
    @classmethod
    def _terms(cls, v):
        if not v:
            raise ValueError("You must accept the terms and privacy policy.")
        return v


class LoginIn(_In):
    email: EmailStr
    password: str = Field(max_length=128)


class EmailIn(_In):
    email: EmailStr


class TokenIn(_In):
    token: str = Field(max_length=2000)


class ResetPasswordIn(_In):
    token: str = Field(max_length=2000)
    password: str = Field(max_length=128)
    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        return _password_ok(v)


class ChangePasswordIn(_In):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)
    @field_validator("new_password")
    @classmethod
    def _pw(cls, v):
        return _password_ok(v)


class ProfileIn(_In):
    full_name: str | None = Field(default=None, max_length=200)
    organisation: str | None = Field(default=None, max_length=200)
    country: str | None = Field(default=None, max_length=80)
    ai_processing_consent: bool | None = None
    retention_days: int | None = Field(default=None, ge=0, le=3650)
    marketing_emails: bool | None = None


class DeleteAccountIn(_In):
    password: str | None = Field(default=None, max_length=128)
    confirm: str

    @field_validator("confirm")
    @classmethod
    def _c(cls, v):
        if v != "DELETE":
            raise ValueError("Type DELETE to confirm.")
        return v


class ConversionIn(_In):
    document_id: str


class GooglePublishIn(_In):
    form_id: str
    publish: bool = True


class MicrosoftExportIn(_In):
    form_id: str


class CheckoutIn(_In):
    plan_code: str = Field(max_length=30)


class VerifyPaymentIn(_In):
    reference: str = Field(max_length=120)


class PlanUpdateIn(_In):
    name: str | None = Field(default=None, max_length=80)
    price_minor: int | None = Field(default=None, ge=0)
    monthly_conversions: int | None = Field(default=None, ge=0)
    max_upload_mb: int | None = Field(default=None, ge=1, le=100)
    is_public: bool | None = None


class AdminUserUpdateIn(_In):
    role: str | None = Field(default=None, pattern="^(user|admin)$")
    is_active: bool | None = None
    plan_code: str | None = None


class SettingIn(_In):
    value: dict


# ------------------------------------------------------------ serialisers
def iso(dt):
    return dt.isoformat() if dt else None


def user_out(u: User, p: Profile | None) -> dict:
    return {
        "id": str(u.id), "email": u.email, "role": u.role, "email_verified": u.email_verified,
        "auth_provider": u.auth_provider, "created_at": iso(u.created_at),
        "has_password": bool(u.password_hash),
        "profile": {
            "full_name": p.full_name if p else "", "organisation": p.organisation if p else "",
            "country": p.country if p else "", "ai_processing_consent": p.ai_processing_consent if p else False,
            "retention_days": p.retention_days if p else 90, "marketing_emails": p.marketing_emails if p else False,
        },
    }


def document_out(d: Document) -> dict:
    return {
        "id": str(d.id), "original_filename": d.original_filename, "file_type": d.file_type,
        "file_size": d.file_size, "page_count": d.page_count, "status": d.status,
        "created_at": iso(d.created_at), "available": d.storage_key is not None,
    }


def conversion_out(c: Conversion, form_id=None, document: Document | None = None) -> dict:
    return {
        "id": str(c.id), "document_id": str(c.document_id), "status": c.status, "stage": c.stage,
        "progress": c.progress, "engine": c.engine, "model": c.model, "used_ocr": c.used_ocr,
        "document_type": c.document_type, "title": c.title, "section_count": c.section_count,
        "question_count": c.question_count, "type_breakdown": c.type_breakdown,
        "overall_confidence": c.overall_confidence, "warnings": c.warnings, "unsupported": c.unsupported,
        "error_message": c.error_message, "processing_ms": c.processing_ms, "attempt": c.attempt,
        "created_at": iso(c.created_at), "finished_at": iso(c.finished_at),
        "form_id": str(form_id) if form_id else None,
        "document": document_out(document) if document else None,
    }


def publication_out(p: Publication) -> dict:
    return {
        "id": str(p.id), "form_id": str(p.form_id), "provider": p.provider, "status": p.status,
        "external_id": p.external_id, "edit_url": p.edit_url, "responder_url": p.responder_url,
        "is_published": p.is_published, "skipped_items": p.skipped_items, "error_message": p.error_message,
        "created_at": iso(p.created_at),
    }


def integration_out(i: Integration) -> dict:
    return {"id": str(i.id), "provider": i.provider, "account_email": i.account_email, "status": i.status,
            "scopes": i.scopes.split(), "last_error": i.last_error, "connected_at": iso(i.created_at)}


def plan_out(p: Plan) -> dict:
    return {"code": p.code, "name": p.name, "price_minor": p.price_minor, "currency": p.currency,
            "interval": p.interval, "monthly_conversions": p.monthly_conversions, "max_upload_mb": p.max_upload_mb,
            "features": p.features, "is_custom_pricing": p.is_custom_pricing, "is_public": p.is_public}


def subscription_out(s: Subscription | None) -> dict | None:
    if s is None:
        return None
    return {"id": str(s.id), "plan_code": s.plan_code, "status": s.status, "provider": s.provider,
            "current_period_start": iso(s.current_period_start), "current_period_end": iso(s.current_period_end),
            "cancel_at_period_end": s.cancel_at_period_end}


def payment_out(p: Payment) -> dict:
    return {"id": str(p.id), "plan_code": p.plan_code, "provider": p.provider, "reference": p.reference,
            "amount_minor": p.amount_minor, "currency": p.currency, "status": p.status,
            "created_at": iso(p.created_at), "verified_at": iso(p.verified_at)}
