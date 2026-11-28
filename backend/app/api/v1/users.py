from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import hash_password, session_token, verify_password
from app.models import Document, Integration, Profile, User
from app.schemas.api import ChangePasswordIn, DeleteAccountIn, ProfileIn, user_out
from app.services.audit import audit
from app.services.storage import get_storage
from app.integrations import google_forms as google
from app.core.security import decrypt

router = APIRouter(prefix="/users", tags=["users"])


def _profile(db: Session, user: User) -> Profile:
    p = db.scalar(select(Profile).where(Profile.user_id == user.id))
    if p is None:
        p = Profile(user_id=user.id)
        db.add(p)
        db.flush()
    return p


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"user": user_out(user, _profile(db, user))}


@router.put("/me")
def update_me(body: ProfileIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = _profile(db, user)
    data = body.model_dump(exclude_none=True)
    if "ai_processing_consent" in data and data["ai_processing_consent"] != p.ai_processing_consent:
        p.ai_consent_at = datetime.now(timezone.utc) if data["ai_processing_consent"] else None
        audit(db, "privacy.ai_consent_changed", user.id, request, granted=data["ai_processing_consent"])
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    return {"user": user_out(user, p)}


@router.post("/me/password")
def change_password(body: ChangePasswordIn, request: Request, response: Response,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.password_hash and not verify_password(body.current_password, user.password_hash):
        raise AppError(400, "invalid_password", "Your current password is incorrect.")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1  # sign out other sessions
    audit(db, "auth.password_changed", user.id, request)
    db.commit()
    s = get_settings()
    response.set_cookie(s.cookie_name, session_token(str(user.id), user.token_version), httponly=True,
                        secure=s.cookie_secure, samesite="lax", max_age=s.access_token_ttl_minutes * 60, path="/")
    return {"ok": True}


@router.delete("/me")
def delete_account(body: DeleteAccountIn, request: Request, response: Response,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.password_hash and not verify_password(body.password or "", user.password_hash):
        raise AppError(400, "invalid_password", "Password is incorrect.")
    storage = get_storage()
    for d in db.scalars(select(Document).where(Document.user_id == user.id)):
        if d.storage_key:
            storage.delete(d.storage_key)
    for integ in db.scalars(select(Integration).where(Integration.user_id == user.id)):
        tok = decrypt(integ.refresh_token_enc) or decrypt(integ.access_token_enc)
        if tok and integ.provider == "google":
            google.revoke(tok)
    audit(db, "account.deleted", None, request, "user", user.id)
    db.delete(user)  # cascades to all user-owned rows
    db.commit()
    response.delete_cookie(get_settings().cookie_name, path="/")
    return {"ok": True}
