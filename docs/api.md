# API reference

Interactive OpenAPI docs: `/api/docs` (Swagger) and `/api/redoc`. Base path: `/api/v1`.

**Auth:** session cookie (browser) or `Authorization: Bearer <token>`. Cookie-authenticated writes require the `X-Requested-With` header.

**Errors** always look like this:
```json
{ "error": { "code": "conversion_limit_reached", "message": "Human-readable message", "details": {} } }
```
Common codes: `unauthorized` (401), `forbidden` / `csrf_failed` / `email_not_verified` (403), `not_found` (404), `email_taken` / `already_processing` (409), `file_removed` (410), `file_too_large` (413), `validation_error` / `invalid_schema` (422), `rate_limited` (429), `conversion_limit_reached` / `plan_upgrade_required` (402), `google_publish_failed` (502), `*_not_configured` / `payments_unavailable` (503).

| Method | Path | Purpose |
|---|---|---|
| POST | /auth/register | Create account (sets session cookie, sends verification email) |
| POST | /auth/login · /auth/logout · /auth/logout-all | Session management |
| GET | /auth/me | Current user |
| POST | /auth/verify-email · /auth/resend-verification | Email verification |
| POST | /auth/forgot-password · /auth/reset-password | Password reset (no user enumeration; tokens are single-use) |
| GET | /auth/google/login · /auth/google/callback | Google sign-in |
| GET/PUT/DELETE | /users/me | Profile, privacy settings, account deletion |
| POST | /users/me/password | Change password |
| POST | /documents/upload | Multipart upload (`file`) |
| GET | /documents · /documents/{id} · /documents/{id}/download | List (paged, `q`), detail, original file |
| DELETE | /documents/{id} | Delete the document, its file and its conversions |
| POST | /conversions | `{document_id}` → 202, processed in the background |
| GET | /conversions | Paged history: `q`, `status`, `document_type`, `page`, `page_size` |
| GET | /conversions/{id} | Status, stage, progress, summary, `form_id` |
| POST | /conversions/{id}/retry | Retry a failed conversion |
| DELETE | /conversions/{id} | Delete |
| GET | /forms/{id} | Schema, versions, publications |
| PUT | /forms/{id} | Body: full universal schema → new version |
| GET | /forms/{id}/export?format=json\|csv\|docx\|pdf\|microsoft | File download |
| GET | /integrations | Connected accounts and server capabilities |
| POST | /integrations/google/connect | Returns the Google authorisation URL |
| GET | /integrations/google/callback | OAuth redirect target |
| POST | /integrations/google/publish | `{form_id, publish}` → real form ID, edit URL, responder URL, publish state |
| POST | /integrations/microsoft/export | `{form_id}` → Quick Import .docx |
| DELETE | /integrations/{id} | Disconnect and revoke the token |
| GET | /plans | Public plan catalogue (single source of pricing) |
| GET | /subscriptions | Current plan, subscription, usage |
| POST | /subscriptions/checkout | `{plan_code}` → Paystack `authorization_url` |
| POST | /subscriptions/verify | `{reference}` → server-side verification |
| POST | /subscriptions/webhook | Paystack webhook (`x-paystack-signature` HMAC-SHA512) |
| POST | /subscriptions/cancel · /subscriptions/resume | Cancel or resume renewal at period end |
| GET | /payments/history | Payment records |
| GET | /dashboard/summary · /dashboard/usage | Dashboard data |
| GET | /admin/overview · /admin/users · /admin/plans · /admin/errors · /admin/audit-logs · /admin/settings | Admin only |
| PATCH | /admin/users/{id} · /admin/plans/{code} | Admin only |
| PUT | /admin/settings/{key} | Admin only |
| GET | /api/health · /api/health/ready | Liveness and readiness (no auth) |
