"""Google OAuth 2.0 + Google Forms API publishing.

Uses only documented endpoints:
  * https://developers.google.com/workspace/forms/api/reference/rest
  * forms.create (only title/documentTitle allowed; `unpublished` query param)
  * forms.batchUpdate (createItem / updateFormInfo / updateSettings)
  * forms.setPublishSettings (publishState)
  * forms.get (to verify the result and read responderUri / publishSettings)

Scope requested: forms.body (create/edit forms the user owns) + openid/email
(to show which Google account is connected). Nothing else.
"""
from __future__ import annotations

import logging
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx

from app.core.config import get_settings
from app.schemas.form_schema import FormSchema, Question, QuestionType, iter_sections

log = logging.getLogger(__name__)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
FORMS_API = "https://forms.googleapis.com/v1/forms"
FORMS_SCOPE = "https://www.googleapis.com/auth/forms.body"
SCOPES = ["openid", "email", FORMS_SCOPE]
LOGIN_SCOPES = ["openid", "email", "profile"]


class GoogleError(Exception):
    def __init__(self, message: str, status: int | None = None, reauth: bool = False):
        super().__init__(message)
        self.message = message
        self.status = status
        self.reauth = reauth


def is_configured() -> bool:
    s = get_settings()
    return bool(s.google_client_id and s.google_client_secret)


def authorization_url(state: str, scopes: list[str] = SCOPES, redirect_uri: str | None = None, offline: bool = True) -> str:
    s = get_settings()
    params = {
        "client_id": s.google_client_id,
        "redirect_uri": redirect_uri or s.google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "state": state,
        "include_granted_scopes": "true",
    }
    if offline:
        params.update(access_type="offline", prompt="consent")
    return f"{AUTH_URL}?{urllib.parse.urlencode(params)}"


@dataclass
class TokenSet:
    access_token: str
    refresh_token: str | None
    expires_at: datetime
    scope: str
    email: str | None = None
    sub: str | None = None
    name: str | None = None


def _client() -> httpx.Client:
    return httpx.Client(timeout=30.0)


def exchange_code(code: str, redirect_uri: str | None = None) -> TokenSet:
    s = get_settings()
    with _client() as c:
        r = c.post(TOKEN_URL, data={
            "code": code, "client_id": s.google_client_id, "client_secret": s.google_client_secret,
            "redirect_uri": redirect_uri or s.google_redirect_uri, "grant_type": "authorization_code",
        })
        if r.status_code != 200:
            raise GoogleError(f"Google rejected the authorisation code ({r.status_code}).", r.status_code)
        t = r.json()
        info = c.get(USERINFO_URL, headers={"Authorization": f"Bearer {t['access_token']}"})
        ui = info.json() if info.status_code == 200 else {}
    return TokenSet(
        access_token=t["access_token"], refresh_token=t.get("refresh_token"),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=int(t.get("expires_in", 3600)) - 60),
        scope=t.get("scope", ""), email=ui.get("email") if ui.get("email_verified", True) else None,
        sub=ui.get("sub"), name=ui.get("name"),
    )


def refresh(refresh_token: str) -> tuple[str, datetime]:
    s = get_settings()
    with _client() as c:
        r = c.post(TOKEN_URL, data={
            "client_id": s.google_client_id, "client_secret": s.google_client_secret,
            "refresh_token": refresh_token, "grant_type": "refresh_token",
        })
    if r.status_code != 200:
        raise GoogleError("Your Google connection has expired. Please reconnect your Google account.", r.status_code, reauth=True)
    t = r.json()
    return t["access_token"], datetime.now(timezone.utc) + timedelta(seconds=int(t.get("expires_in", 3600)) - 60)


def revoke(token: str) -> None:
    try:
        with _client() as c:
            c.post(REVOKE_URL, params={"token": token})
    except httpx.HTTPError:
        log.warning("Google token revoke failed")


# ------------------------------------------------------------ form mapping
@dataclass
class BuildPlan:
    requests: list[dict]
    skipped: list[dict] = field(default_factory=list)
    is_quiz: bool = False


def _question_body(q: Question, plan: BuildPlan, is_quiz: bool) -> dict | None:
    t = q.type
    body: dict = {"required": q.required}
    if t == QuestionType.short_text:
        body["textQuestion"] = {"paragraph": False}
    elif t == QuestionType.long_text:
        body["textQuestion"] = {"paragraph": True}
    elif t == QuestionType.number:
        body["textQuestion"] = {"paragraph": False}
        plan.skipped.append({"id": q.id, "reason": "Number validation cannot be configured through the Google Forms API; "
                             "created as a short-answer question."})
    elif t == QuestionType.date:
        body["dateQuestion"] = {"includeTime": False, "includeYear": True}
    elif t in (QuestionType.single_choice, QuestionType.multiple_choice, QuestionType.dropdown, QuestionType.true_false):
        if not q.options:
            plan.skipped.append({"id": q.id, "reason": "Choice question has no options; skipped."})
            return None
        kind = {QuestionType.multiple_choice: "CHECKBOX", QuestionType.dropdown: "DROP_DOWN"}.get(t, "RADIO")
        opts: list[dict] = []
        seen = set()
        for o in q.options:
            if o.label in seen:  # Google rejects duplicate option values
                continue
            seen.add(o.label)
            opts.append({"value": o.label})
        if q.allow_other and kind != "DROP_DOWN":
            opts.append({"isOther": True})
        body["choiceQuestion"] = {"type": kind, "options": opts}
        if is_quiz and q.answer_key and q.answer_key.correct_values:
            by_val = {o.value: o.label for o in q.options}
            answers = [{"value": by_val[v]} for v in q.answer_key.correct_values if v in by_val]
            if answers:
                body["grading"] = {"pointValue": int(q.answer_key.points or 1), "correctAnswers": {"answers": answers}}
    elif t == QuestionType.rating:
        sc = q.scale
        low, high = (sc.min, sc.max) if sc else (1, 5)
        if low not in (0, 1) or not (2 <= high <= 10):
            plan.skipped.append({"id": q.id, "reason": f"Google Forms scales must start at 0 or 1 and end between 2 and 10 (got {low}-{high}); adjusted."})
            low, high = (0 if low == 0 else 1), max(2, min(10, high))
        scale = {"low": low, "high": high}
        if sc and sc.min_label:
            scale["lowLabel"] = sc.min_label
        if sc and sc.max_label:
            scale["highLabel"] = sc.max_label
        body["scaleQuestion"] = scale
    elif t == QuestionType.likert:
        labels = (q.scale.labels if q.scale and q.scale.labels else
                  [str(i) for i in range(q.scale.min, q.scale.max + 1)] if q.scale else [])
        body["choiceQuestion"] = {"type": "RADIO", "options": [{"value": x} for x in labels]}
    else:
        plan.skipped.append({"id": q.id, "reason": f"Unsupported question type {t.value}."})
        return None
    return body


def build_requests(form: FormSchema) -> BuildPlan:
    plan = BuildPlan(requests=[], is_quiz=form.scoring.is_quiz)
    reqs = plan.requests
    desc = "\n\n".join(x for x in (form.description, form.instructions) if x)
    if desc:
        reqs.append({"updateFormInfo": {"info": {"description": desc[:4000]}, "updateMask": "description"}})
    if plan.is_quiz:
        reqs.append({"updateSettings": {"settings": {"quizSettings": {"isQuiz": True}}, "updateMask": "quizSettings.isQuiz"}})
    idx = 0
    first = True
    for s in iter_sections(form.sections):
        if not s.questions:
            continue
        if s.title or s.description:
            if first:
                # First section: a page break before any question is not allowed to be empty; use a text item.
                item = {"title": s.title[:500] or " ", "textItem": {}}
            else:
                item = {"title": s.title[:500] or "Section", "pageBreakItem": {}}
            if s.description:
                item["description"] = s.description[:4000]
            reqs.append({"createItem": {"item": item, "location": {"index": idx}}})
            idx += 1
        first = False
        for q in s.questions:
            title = (f"{q.number}. " if q.number and q.number.isdigit() else "") + q.text
            title = title.replace("\n", " ")[:4000]
            if q.type == QuestionType.likert and q.statements and q.scale:
                labels = q.scale.labels or [str(i) for i in range(q.scale.min, q.scale.max + 1)]
                item = {"title": title, "questionGroupItem": {
                    "questions": [{"required": q.required, "rowQuestion": {"title": st[:4000]}} for st in q.statements],
                    "grid": {"columns": {"type": "RADIO", "options": [{"value": x} for x in labels]}},
                }}
            else:
                body = _question_body(q, plan, plan.is_quiz)
                if body is None:
                    continue
                item = {"title": title, "questionItem": {"question": body}}
            if q.description:
                item["description"] = q.description[:4000]
            reqs.append({"createItem": {"item": item, "location": {"index": idx}}})
            idx += 1
    return plan


@dataclass
class PublishResult:
    form_id: str
    edit_url: str
    responder_url: str | None
    is_published: bool | None
    is_accepting_responses: bool | None
    skipped: list[dict]
    items_created: int


class FormsClient:
    def __init__(self, access_token: str):
        self.h = {"Authorization": f"Bearer {access_token}"}

    def _check(self, r: httpx.Response, what: str):
        if r.status_code in (401, 403):
            msg = "Google denied access. Please reconnect your Google account." if r.status_code == 401 else \
                f"Google denied permission to {what}."
            try:
                msg += " " + r.json().get("error", {}).get("message", "")
            except ValueError:
                pass
            raise GoogleError(msg.strip(), r.status_code, reauth=r.status_code == 401)
        if r.status_code >= 400:
            try:
                detail = r.json().get("error", {}).get("message", r.text[:300])
            except ValueError:
                detail = r.text[:300]
            raise GoogleError(f"Google Forms API error while trying to {what}: {detail}", r.status_code)
        return r.json()

    def publish(self, form: FormSchema, make_public: bool = True) -> PublishResult:
        plan = build_requests(form)
        with httpx.Client(timeout=60.0) as c:
            created = self._check(c.post(FORMS_API, headers=self.h, params={"unpublished": "true"},
                                         json={"info": {"title": form.title[:300], "documentTitle": form.title[:300]}}),
                                  "create the form")
            form_id = created["formId"]
            if plan.requests:
                for i in range(0, len(plan.requests), 400):
                    self._check(c.post(f"{FORMS_API}/{form_id}:batchUpdate", headers=self.h,
                                       json={"requests": plan.requests[i:i + 400], "includeFormInResponse": False}),
                                "add questions")
            if make_public:
                self._check(c.post(f"{FORMS_API}/{form_id}:setPublishSettings", headers=self.h, json={
                    "publishSettings": {"publishState": {"isPublished": True, "isAcceptingResponses": True}},
                    "updateMask": "publishState",
                }), "publish the form")
            # Verify the actual state rather than assuming success.
            final = self._check(c.get(f"{FORMS_API}/{form_id}", headers=self.h), "read back the form")
        ps = (final.get("publishSettings") or {}).get("publishState") or {}
        return PublishResult(
            form_id=form_id,
            edit_url=f"https://docs.google.com/forms/d/{form_id}/edit",
            responder_url=final.get("responderUri"),
            is_published=ps.get("isPublished"),
            is_accepting_responses=ps.get("isAcceptingResponses"),
            skipped=plan.skipped,
            items_created=len(final.get("items", [])),
        )
