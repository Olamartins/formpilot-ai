# FormPilot AI

**From document to digital form in minutes.**

FormPilot AI turns Word (.docx) and PDF questionnaires, surveys, quizzes and assessments into structured digital forms. It publishes them to **Google Forms** through the official API, or prepares a Word document for **Microsoft Forms Quick Import**.

| Layer | Stack |
|---|---|
| Frontend | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 4, shadcn-style components, Lucide, React Hook Form + Zod, TanStack Query |
| Backend | Python 3.13, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, background tasks |
| Data | PostgreSQL (SQLite for local development and tests), local object storage behind a storage interface |
| Documents | python-docx, PyMuPDF, optional PaddleOCR |
| AI | Provider abstraction: offline rule engine (default) or Claude (`claude-opus-5-5`) with JSON-schema structured output |
| Integrations | Google OAuth 2.0 + Google Forms API, Microsoft Forms Quick Import export, Paystack (Stripe slot reserved) |

## Quick start (local)

Prerequisites: Python 3.12+ (3.13 recommended), Node 20+.

```bash
# Backend
cd backend
python -m venv .venv
.venv/Scripts/activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp ../.env.example .env           # adjust as needed; the defaults work locally
alembic upgrade head              # or let dev mode auto-create the SQLite schema
uvicorn app.main:app --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev                       # http://localhost:3000 (proxies /api to :8000)
```

API docs: http://localhost:8000/api/docs. With the console email backend, verification and reset emails are written to the backend log.

Full stack with PostgreSQL: `docker compose up --build` (see [docs/deployment.md](docs/deployment.md)).

## Tests

```bash
cd backend && pytest                       # 21 API, auth, isolation, billing, integration-adapter and accuracy tests
python -m tests.accuracy_report            # extraction accuracy over the synthetic dataset
cd frontend && npm test                    # 15 component and logic tests (Vitest)
npm run typecheck && npm run build
```

## Implementation status

Verified means covered by automated tests and/or exercised end to end in a browser against the running app.

| Area | Status |
|---|---|
| Registration, login, logout, email verification, password reset, session revocation | ✅ Verified |
| Google sign-in (OIDC) | ⚠️ Implemented; needs Google OAuth credentials to verify live |
| Upload validation (magic bytes, zip-bomb/macro/active-content checks, plan size limits) | ✅ Verified |
| DOCX/PDF parsing (headings, lists, tables, numbering) | ✅ Verified |
| OCR | ⚠️ Scanned pages are detected. Local OCR runs only if PaddleOCR is installed; otherwise the Claude provider reads the PDF (with consent) or a clear error is shown |
| Rule-based extraction engine | ✅ Verified (100% on the synthetic dataset; see the accuracy notes below) |
| Claude extraction provider | ⚠️ Implemented and unit-tested with a stubbed client; not yet run against the live API (needs `ANTHROPIC_API_KEY`) |
| Universal form schema (versioned, strict) and validation warnings | ✅ Verified |
| Conversion history, search, filters, pagination, edit with version history, delete | ✅ Verified |
| Exports: JSON, CSV, Word, PDF, Microsoft Forms Quick Import .docx | ✅ Verified |
| Google Forms OAuth + publish (create → batchUpdate → setPublishSettings → read back) | ⚠️ Implemented; request mapping is tested against a mocked HTTP layer. Needs Google Cloud credentials to verify live |
| Paystack checkout, server-side verify, HMAC-verified webhook, plan activation | ⚠️ Signature checks, amount checks and idempotency are tested with a mocked Paystack API. Needs `sk_test_` keys to verify live |
| Usage limits enforced server-side; failed conversions not billed | ✅ Verified |
| Admin dashboard (users, plans, revenue, AI cost, errors, audit log, health) | ✅ Verified |
| Responsive UI (desktop, tablet, mobile) | ✅ Checked in browser at desktop and 375 px |

### Accuracy notes

The rule engine scores 100% on question extraction, classification, options, ordering, sections and answer keys. That result covers **10 synthetic, conventionally formatted documents** (`backend/tests/dataset.py`). It is a regression gate (≥95% enforced in CI), **not** evidence of 95% accuracy on arbitrary real-world documents. Before claiming production accuracy, add anonymised real questionnaires to the dataset and measure both engines.

## Credentials required for full functionality

| Feature | Variables |
|---|---|
| AI-assisted extraction | `AI_PROVIDER=anthropic`, `ANTHROPIC_API_KEY` |
| Google sign-in and Google Forms publishing | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` |
| Payments | `PAYSTACK_SECRET_KEY` (`sk_test_…` for sandbox) |
| Production email | `EMAIL_BACKEND=smtp`, `SMTP_*` |
| Production security | `SECRET_KEY`, `TOKEN_ENCRYPTION_KEY`, `COOKIE_SECURE=true` (the app refuses to start in production without these) |

## Repository layout

```
backend/   FastAPI app (app/api, core, models, schemas, services, integrations, ai, document_processing), tests, Alembic migrations
frontend/  Next.js app (app/, components/, hooks/, lib/, types/), Vitest tests
docs/      architecture.md, api.md, database.md, deployment.md, samples/
```

See [docs/architecture.md](docs/architecture.md) for design decisions.
