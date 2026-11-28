from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.api.v1.forms import _filename, load_schema, owned_form
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, not_found
from app.core.security import create_token, decode_token, decrypt, encrypt
from app.integrations import google_forms as google
from app.integrations.exporters import export_microsoft_docx
from app.models import Integration, Publication, User
from app.schemas.api import GooglePublishIn, MicrosoftExportIn, integration_out, publication_out
from app.services.audit import audit
from app.services.billing import require_feature

router = APIRouter(prefix="/integrations", tags=["integrations"])
NONCE_COOKIE = "fp_gconnect_nonce"


@router.get("")
def list_integrations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Integration).where(Integration.user_id == user.id))
    return {
        "items": [integration_out(i) for i in rows],
        "available": {
            "google": {"configured": google.is_configured(), "scopes": google.SCOPES},
            "microsoft": {"mode": "quick_import_export",
                          "note": "Microsoft Forms has no generally available API for creating forms. "
                                  "FormPilot generates a Word document for Microsoft Forms Quick Import."},
        },
    }


@router.post("/google/connect")
def google_connect(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not google.is_configured():
        raise AppError(503, "google_not_configured",
                       "Google integration is not configured on this server (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).")
    require_feature(db, user.id, "google_forms", "Google Forms publishing")
    nonce = secrets.token_urlsafe(16)
    response.set_cookie(NONCE_COOKIE, nonce, httponly=True, secure=get_settings().cookie_secure, samesite="lax",
                        max_age=600, path="/")
    state = create_token(str(user.id), "google_connect", timedelta(minutes=10), n=nonce)
    return {"authorization_url": google.authorization_url(state)}


@router.get("/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", error: str = "", db: Session = Depends(get_db)):
    s = get_settings()
    done = f"{s.frontend_url}/dashboard/integrations"
    st = decode_token(state, "google_connect") if state else None
    nonce = request.cookies.get(NONCE_COOKIE)
    if error:
        return RedirectResponse(f"{done}?google=denied", status_code=302)
    if not st or not nonce or not secrets.compare_digest(st.get("n", ""), nonce) or not code:
        return RedirectResponse(f"{done}?google=invalid_state", status_code=302)
    user = db.get(User, uuid.UUID(st["sub"]))
    if user is None:
        return RedirectResponse(f"{done}?google=invalid_state", status_code=302)
    try:
        t = google.exchange_code(code)
    except google.GoogleError:
        return RedirectResponse(f"{done}?google=exchange_failed", status_code=302)
    if google.FORMS_SCOPE not in t.scope.split():
        return RedirectResponse(f"{done}?google=missing_scope", status_code=302)
    integ = db.scalar(select(Integration).where(Integration.user_id == user.id, Integration.provider == "google"))
    if integ is None:
        integ = Integration(user_id=user.id, provider="google")
        db.add(integ)
    integ.account_email = t.email
    integ.scopes = t.scope
    integ.access_token_enc = encrypt(t.access_token)
    if t.refresh_token:
        integ.refresh_token_enc = encrypt(t.refresh_token)
    integ.expires_at = t.expires_at
    integ.status, integ.last_error = "connected", None
    audit(db, "integration.google_connected", user.id, request, "integration", integ.id)
    db.commit()
    resp = RedirectResponse(f"{done}?google=connected", status_code=302)
    resp.delete_cookie(NONCE_COOKIE, path="/")
    return resp


def _google_access_token(db: Session, integ: Integration) -> str:
    exp = integ.expires_at
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    token = decrypt(integ.access_token_enc)
    if token and exp and exp > datetime.now(timezone.utc):
        return token
    refresh = decrypt(integ.refresh_token_enc)
    if not refresh:
        integ.status = "reauth_required"
        db.commit()
        raise AppError(401, "google_reauth_required", "Please reconnect your Google account.")
    try:
        token, exp = google.refresh(refresh)
    except google.GoogleError as e:
        integ.status, integ.last_error = "reauth_required", e.message
        db.commit()
        raise AppError(401, "google_reauth_required", e.message)
    integ.access_token_enc, integ.expires_at = encrypt(token), exp
    db.commit()
    return token


@router.post("/google/publish", dependencies=[Depends(rate_limit("publish", 10))])
def google_publish(body: GooglePublishIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_feature(db, user.id, "google_forms", "Google Forms publishing")
    f = owned_form(db, user, body.form_id)
    integ = db.scalar(select(Integration).where(Integration.user_id == user.id, Integration.provider == "google"))
    if integ is None:
        raise AppError(400, "google_not_connected", "Connect your Google account first.")
    token = _google_access_token(db, integ)
    pub = Publication(user_id=user.id, form_id=f.id, provider="google_forms", status="failed")
    try:
        res = google.FormsClient(token).publish(load_schema(f), make_public=body.publish)
    except google.GoogleError as e:
        pub.error_message = e.message
        integ.last_error = e.message
        if e.reauth:
            integ.status = "reauth_required"
        db.add(pub)
        audit(db, "integration.google_publish_failed", user.id, request, "form", f.id, error=e.message)
        db.commit()
        raise AppError(502, "google_publish_failed", e.message, {"publication": publication_out(pub)})
    pub.status = "published" if res.is_published else "created"
    pub.external_id, pub.edit_url, pub.responder_url = res.form_id, res.edit_url, res.responder_url
    pub.is_published, pub.skipped_items = res.is_published, res.skipped
    integ.last_error = None
    db.add(pub)
    audit(db, "integration.google_published", user.id, request, "form", f.id, external_id=res.form_id)
    db.commit()
    return {"publication": publication_out(pub), "items_created": res.items_created,
            "accepting_responses": res.is_accepting_responses}


@router.post("/microsoft/export")
def microsoft_export(body: MicrosoftExportIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    f = owned_form(db, user, body.form_id)
    data = export_microsoft_docx(load_schema(f))
    db.add(Publication(user_id=user.id, form_id=f.id, provider="microsoft_quick_import", status="exported"))
    audit(db, "integration.microsoft_exported", user.id, request, "form", f.id)
    db.commit()
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{_filename(f.title, "docx", "_MicrosoftForms")}"'})


@router.delete("/{integration_id}")
def delete_integration(integration_id: str, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        iid = uuid.UUID(integration_id)
    except ValueError:
        raise not_found("Integration")
    integ = db.get(Integration, iid)
    if integ is None or integ.user_id != user.id:
        raise not_found("Integration")
    tok = decrypt(integ.refresh_token_enc) or decrypt(integ.access_token_enc)
    if tok and integ.provider == "google":
        google.revoke(tok)
    audit(db, "integration.disconnected", user.id, request, "integration", integ.id, provider=integ.provider)
    db.delete(integ)
    db.commit()
    return {"ok": True}
