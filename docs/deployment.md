# Deployment and configuration guide

## Topology

- **Frontend:** Vercel (root directory `frontend`). Set `BACKEND_URL` to the API's internal or public URL and `NEXT_PUBLIC_SITE_URL` to the site origin.
- **Backend:** Render, AWS (ECS/App Runner) or similar, using `backend/Dockerfile`. The container runs `alembic upgrade head`, then uvicorn.
- **Database:** Supabase Postgres or another managed PostgreSQL. `DATABASE_URL=postgresql+psycopg://…`
- **Storage:** a persistent volume mounted at `STORAGE_DIR`, or implement the `Storage` interface (`app/services/storage.py`) for Supabase Storage or S3.

Because the browser talks only to the Next.js origin (`/api/*` is proxied), set `FRONTEND_URL` and `BACKEND_PUBLIC_URL` to the **site origin**. Register OAuth redirect URIs on that origin.

## Production checklist

1. `ENVIRONMENT=production`. Start-up fails if any of the following is missing:
   - a strong `SECRET_KEY`;
   - `TOKEN_ENCRYPTION_KEY` (a Fernet key);
   - `COOKIE_SECURE=true` (HTTPS only);
   - a PostgreSQL `DATABASE_URL`.
2. `CORS_ORIGINS` set to the site origin; `ADMIN_EMAILS` set for bootstrap admins.
3. Email: `EMAIL_BACKEND=smtp` with `SMTP_*`.
4. Schedule the jobs:
   - `python -m app.jobs purge-files` daily (retention);
   - `python -m app.jobs expire-subs` hourly.
5. Error monitoring: forward the structured JSON logs (production format) to your log platform. Add Sentry's FastAPI/Next.js SDKs if desired.
6. With more than one API instance: replace the in-process rate limiter with Redis, and move conversions to a queue worker (see architecture.md).

## Google Cloud (Forms publishing and Google sign-in)

1. Create a Google Cloud project. Enable the **Google Forms API**.
2. OAuth consent screen: add the scopes `openid`, `email`, `profile` and `https://www.googleapis.com/auth/forms.body`. While unverified, add test users.
3. Create an OAuth client of type *Web application*. Authorised redirect URIs:
   - `https://YOUR_SITE/api/v1/integrations/google/callback`
   - `https://YOUR_SITE/api/v1/auth/google/callback`
   - plus the same paths on `http://localhost:3000` for development.
4. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `GOOGLE_REDIRECT_URI`.
5. **Verify live:** connect a test Google account, publish a sample from `docs/samples/`, and open the returned edit and responder links. Who can respond is governed by the Google account's sharing policy (Workspace domains often restrict this to the organisation).

## Paystack

1. Create a Paystack account. Use **test** keys (`sk_test_…`) first.
2. Set `PAYSTACK_SECRET_KEY` and `PAYSTACK_PUBLIC_KEY`.
3. Dashboard → Settings → API Keys & Webhooks: set the webhook URL to `https://YOUR_SITE/api/v1/subscriptions/webhook`.
4. Callback URL: the app sends `FRONTEND_URL/dashboard/billing/callback` with each transaction.
5. **Verify live in test mode:** upgrade with a Paystack test card. Confirm the plan activates only after verification, and that the webhook returns 200.

Prices and limits live in the `plans` table. Change them in **Admin → Plans**; no code change is needed.

## Claude (AI-assisted extraction)

1. Set `AI_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`. `ANTHROPIC_MODEL` defaults to `claude-opus-5-5`.
2. Users must opt in under Settings → Privacy. Without consent, the built-in engine is used.
3. Monitor token usage and estimated cost in **Admin → Overview**. Tune `AI_*_COST_PER_MTOK` to your contract.
4. **Verify live:** convert each file in `docs/samples/` with consent enabled, and compare results with `python -m tests.accuracy_report`. Extend the dataset with real documents before changing prompts or models.

## OCR

Text-layer PDFs need nothing extra. For scanned PDFs without Claude, install `paddleocr` and `paddlepaddle` in the backend image (large; CPU is fine). `/api/health/ready` reports `ocr_local`.

## CI suggestion

```yaml
- run: cd backend && pip install -r requirements-dev.txt && pytest
- run: cd frontend && npm ci && npm run typecheck && npm test && npm run build
```
