from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import (
    create_token,
    decode_token,
    email_token_matches,
    email_verification_token,
    hash_password,
    password_reset_token,
    reset_token_matches,
    session_token,
    verify_password,
)
from app.integrations import google_forms as google
from app.models import Profile, User
from app.schemas.api import EmailIn, LoginIn, RegisterIn, ResetPasswordIn, TokenIn, user_out
from app.services.audit import audit
from app.services.email import send_email

router = APIRouter(prefix="/auth", tags=["auth"])
_DUMMY_HASH = hash_password("timing-equaliser-1")


def _set_session(response: Response, user: User) -> str:
    s = get_settings()
    token = session_token(str(user.id), user.token_version)
    response.set_cookie(s.cookie_name, token, httponly=True, secure=s.cookie_secure, samesite="lax",
                        max_age=s.access_token_ttl_minutes * 60, path="/")
    return token


def _send_verification(user: User) -> None:
    s = get_settings()
    link = f"{s.frontend_url}/verify-email?token={email_verification_token(str(user.id), user.email)}"
    send_email(user.email, "Verify your FormPilot AI email",
               f"Welcome to FormPilot AI!\n\nConfirm your email address by opening this link:\n{link}\n\n"
               f"The link expires in {s.email_token_ttl_hours} hours.")


def _new_user(db: Session, email: str, full_name: str = "", **kw) -> tuple[User, Profile]:
    s = get_settings()
    is_admin = email.lower() in [e.lower() for e in s.admin_emails]
    user = User(email=email.lower(), role="admin" if is_admin else "user", **kw)
    db.add(user)
    db.flush()
    prof = Profile(user_id=user.id, full_name=full_name)
    db.add(prof)
    return user, prof


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit("auth"))])
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(func.count()).select_from(User).where(User.email == email)):
        raise AppError(409, "email_taken", "An account with this email already exists.")
    user, prof = _new_user(db, email, full_name=body.full_name, password_hash=hash_password(body.password),
                           last_login_at=datetime.now(timezone.utc))
    audit(db, "auth.register", user.id, request)
    db.commit()
    _send_verification(user)
    token = _set_session(response, user)
    return {"user": user_out(user, prof), "access_token": token}


@router.post("/login", dependencies=[Depends(rate_limit("auth"))])
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        audit(db, "auth.login_failed", user.id if user else None, request, email=body.email.lower())
        db.commit()
        raise AppError(401, "invalid_credentials", "Incorrect email or password.")
    if not user.is_active:
        raise AppError(403, "account_disabled", "This account has been disabled.")
    user.last_login_at = datetime.now(timezone.utc)
    audit(db, "auth.login", user.id, request)
    db.commit()
    token = _set_session(response, user)
    prof = db.scalar(select(Profile).where(Profile.user_id == user.id))
    return {"user": user_out(user, prof), "access_token": token}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(get_settings().cookie_name, path="/")
    return {"ok": True}


@router.post("/logout-all")
def logout_all(response: Response, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.token_version += 1  # invalidates every existing session token
    audit(db, "auth.logout_all", user.id, request)
    db.commit()
    response.delete_cookie(get_settings().cookie_name, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = db.scalar(select(Profile).where(Profile.user_id == user.id))
    return {"user": user_out(user, prof)}


@router.post("/verify-email", dependencies=[Depends(rate_limit("auth"))])
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_db)):
    data = decode_token(body.token, "verify_email")
    user = db.get(User, uuid.UUID(data["sub"])) if data else None
    if not user or not email_token_matches(data, user.email):
        raise AppError(400, "invalid_token", "This verification link is invalid or has expired.")
    user.email_verified = True
    audit(db, "auth.email_verified", user.id, request)
    db.commit()
    return {"ok": True}


@router.post("/resend-verification", dependencies=[Depends(rate_limit("resend", 3))])
def resend_verification(user: User = Depends(get_current_user)):
    if not user.email_verified:
        _send_verification(user)
    return {"ok": True}


@router.post("/forgot-password", dependencies=[Depends(rate_limit("forgot", 5))])
def forgot_password(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user and user.is_active:
        s = get_settings()
        link = f"{s.frontend_url}/reset-password?token={password_reset_token(str(user.id), user.password_hash)}"
        send_email(user.email, "Reset your FormPilot AI password",
                   f"We received a request to reset your password.\n\nReset it here:\n{link}\n\n"
                   f"The link expires in {s.password_reset_ttl_minutes} minutes. If you did not ask for this, ignore this email.")
        audit(db, "auth.password_reset_requested", user.id, request)
        db.commit()
    # Same response whether or not the account exists (no user enumeration).
    return {"ok": True, "message": "If an account exists for that email, a reset link has been sent."}


@router.post("/reset-password", dependencies=[Depends(rate_limit("auth"))])
def reset_password(body: ResetPasswordIn, request: Request, db: Session = Depends(get_db)):
    data = decode_token(body.token, "reset_password")
    user = db.get(User, uuid.UUID(data["sub"])) if data else None
    if not user or not reset_token_matches(data, user.password_hash):
        raise AppError(400, "invalid_token", "This reset link is invalid, expired, or has already been used.")
    user.password_hash = hash_password(body.password)
    user.token_version += 1
    user.email_verified = True  # they proved control of the mailbox
    audit(db, "auth.password_reset", user.id, request)
    db.commit()
    return {"ok": True}


# ----------------------------------------------------- Google sign-in (OIDC)
def _login_redirect_uri() -> str:
    return f"{get_settings().backend_public_url}/api/v1/auth/google/callback"


@router.get("/google/login")
def google_login(response: Response):
    if not google.is_configured():
        raise AppError(503, "google_not_configured", "Google sign-in is not configured on this server.")
    nonce = secrets.token_urlsafe(16)
    # The state is bound to this browser via a short-lived httpOnly nonce cookie (login-CSRF protection).
    response.set_cookie("fp_oauth_nonce", nonce, httponly=True, secure=get_settings().cookie_secure,
                        samesite="lax", max_age=600, path="/")
    state = create_token("anon", "google_login", timedelta(minutes=10), n=nonce)
    return {"authorization_url": google.authorization_url(state, google.LOGIN_SCOPES, _login_redirect_uri(), offline=False)}


@router.get("/google/callback")
def google_login_callback(request: Request, code: str = "", state: str = "", error: str = "", db: Session = Depends(get_db)):
    s = get_settings()
    fail = RedirectResponse(f"{s.frontend_url}/login?error=google", status_code=302)
    st = decode_token(state, "google_login") if state else None
    nonce = request.cookies.get("fp_oauth_nonce")
    if error or not code or not st or not nonce or not secrets.compare_digest(st.get("n", ""), nonce):
        return fail
    try:
        tokens = google.exchange_code(code, _login_redirect_uri())
    except google.GoogleError:
        return fail
    if not tokens.email or not tokens.sub:
        return fail
    user = db.scalar(select(User).where(User.google_sub == tokens.sub)) or \
        db.scalar(select(User).where(User.email == tokens.email.lower()))
    if user is None:
        user, _ = _new_user(db, tokens.email, full_name=tokens.name or "", auth_provider="google",
                            email_verified=True, google_sub=tokens.sub)
        audit(db, "auth.register", user.id, request, provider="google")
    else:
        if not user.is_active:
            return fail
        user.google_sub = user.google_sub or tokens.sub
        user.email_verified = True
    user.last_login_at = datetime.now(timezone.utc)
    audit(db, "auth.login", user.id, request, provider="google")
    db.commit()
    resp = RedirectResponse(f"{s.frontend_url}/dashboard", status_code=302)
    _set_session(resp, user)
    return resp
