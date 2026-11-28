# Architecture

```
Browser ──► Next.js (Vercel) ──/api/* rewrite──► FastAPI (Render/AWS) ──► PostgreSQL (Supabase)
                                                     │                 └─► Object storage
                                                     ├─► Claude API (optional, with consent)
                                                     ├─► Google OAuth / Forms API
                                                     └─► Paystack API (+ webhook)
```

## Key decisions

**One identity source: the FastAPI backend.** The backend owns users, bcrypt password hashes and signed session JWTs. It sets them in an `httpOnly`, `SameSite=Lax` cookie (`Secure` in production). The Next.js server proxies `/api/*`, so the cookie is first-party and no secret ever reaches the browser. Supabase is used as managed PostgreSQL (and can host storage), not as a second auth system. `Authorization: Bearer` is also accepted for API clients.

- CSRF: cookie-authenticated `POST/PUT/PATCH/DELETE` requests must carry `X-Requested-With`, which cross-site forms cannot set.
- Session revocation: each token embeds `users.token_version`. Password changes, "sign out everywhere" and account disabling bump the version, which invalidates every existing session.
- Password reset tokens are bound to a fingerprint of the current password hash, so they are single-use.

**The universal form schema is the central contract** (`backend/app/schemas/form_schema.py`). It is a versioned, strict (`extra="forbid"`) Pydantic model. Extraction engines produce it, the editor edits it, and every exporter or publisher consumes it. `forms.schema_json` is the source of truth. `form_sections`, `form_questions` and `question_options` are a projection rebuilt on each save, used for querying and reporting. Every edit creates a new form version, so history is preserved.

**The document engine is independent of publishing.** The pipeline (`services/conversion.py`) runs: validate → parse (`document_processing/parser.py`) → OCR only where pages have no text layer → extraction provider → `ai/normalize.py` → `ai/validator.py` → persist. Publishers live in `integrations/` and see only the schema.

**AI provider abstraction** (`ai/base.py`). Every provider returns the same flat raw-extraction JSON (`RAW_SCHEMA`), which is easy for LLM structured output to satisfy. A shared normaliser converts it to the strict schema.
- `HeuristicProvider`: deterministic, offline, no third-party data transfer. It is the default and the regression baseline.
- `AnthropicProvider`: Claude with `output_config.format = json_schema`, adaptive thinking and streaming. Document text is wrapped as untrusted data. It handles retries, timeouts, input-size limits, refusal and `max_tokens` stop reasons, and records token and cost data. The LLM output is data only: it is parsed, validated and normalised, and never executed.
- Consent: third-party AI is used only when the user has opted in (`profiles.ai_processing_consent`). Otherwise the rule engine runs and the user is told why.

**Honest integrations.**
- Google Forms: `forms.create` (with `unpublished=true`) → `batchUpdate` → `setPublishSettings` → `forms.get`. The UI reports the publish state *read back from Google*, not an assumed one. Unsupported mappings (for example number validation) are listed as skipped items.
- Microsoft Forms has no generally available API for creating forms. FormPilot exports a Quick Import-ready .docx and shows step-by-step instructions. The architecture keeps a provider slot for a future API.
- Paystack: plans activate only after a server-side `transaction/verify` whose amount and currency match the expected price. Webhooks must pass HMAC-SHA512 signature verification and are re-verified with the API. Activation is idempotent.

**Status model.** A conversion moves through `uploaded → processing → completed | completed_with_warnings | failed`. It is only marked completed after schema validation and the validator pass. Failed conversions refund the usage record and can be retried.

**Background processing.** FastAPI `BackgroundTasks` runs the pipeline in-process and persists stage and progress for polling. For horizontal scale, move `run_conversion(conversion_id)` to a queue worker (RQ, Celery or Cloud Tasks). The function takes only an ID, so no other code changes are needed.

**Rate limiting** is an in-process sliding window per IP and bucket. Swap it for a Redis-backed implementation when running more than one API instance.

## Security checklist

- Input validation on every endpoint (Pydantic, `extra="forbid"`); SQLAlchemy parameterised queries only.
- Upload checks: magic bytes, never filename or MIME type alone. Rejects zip bombs, path traversal, macro-enabled documents, encrypted PDFs, and PDFs with JavaScript, Launch actions or embedded files. Plan-based size limits; files stored under random keys outside the web root.
- Every resource lookup is scoped to `user_id`; missing and foreign resources both return 404.
- OAuth tokens are Fernet-encrypted at rest. The Google OAuth `state` is signed and bound to a browser nonce cookie. Minimal scopes: `forms.body`, `openid`, `email`.
- Audit log covers sign-ins, failed sign-ins, password events, consent changes, uploads, deletions, exports, publishing, billing and admin actions.
- Security headers (HSTS in production, `nosniff`, `DENY` framing, referrer policy), `Cache-Control: no-store` on API responses.
- Production start-up refuses insecure configuration (default secret, missing encryption key, non-secure cookies, SQLite).
- Privacy: retention-based purge job, account deletion with cascade and token revocation, explicit AI consent. Designed with the Nigeria Data Protection Act 2023 and GDPR principles in mind; have counsel review the privacy and terms templates.
