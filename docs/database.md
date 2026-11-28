# Database

PostgreSQL in production; SQLite for local development and tests (same models, portable types). Migrations live in `backend/migrations` (Alembic).

```bash
cd backend
alembic upgrade head                                # apply
alembic revision --autogenerate -m "describe change"   # after editing app/models
```

## Entities

| Table | Purpose / key relationships |
|---|---|
| users | Identity, role (`user`/`admin`), verification, `token_version` for session revocation |
| profiles | 1:1 with users. Name, organisation, AI consent (+ timestamp), retention preference |
| documents | N:1 users. Filename, type, size, SHA-256, storage key, page count, status |
| conversions | N:1 documents and users. Status, stage, progress, engine/model, summary metrics, warnings, tokens, cost |
| forms | N:1 conversions. Versioned (`version`, `is_current`); `schema_json` is the source of truth |
| form_sections → form_questions → question_options | Normalised projection of the current schema (nested sections via `parent_id`) |
| publications | Publishing and export history per form version (Google form ID, URLs, published state, skipped items) |
| integrations | N:1 users, unique per provider. Fernet-encrypted access and refresh tokens |
| plans | Configurable catalogue (price, limits, features). Seeded on start-up, editable by admins |
| subscriptions | N:1 users. Plan, period, cancel-at-period-end |
| payments | N:1 users. Unique provider reference, amount, status, verification time |
| usage_records | Conversions per `YYYY-MM` period (deleted for failed conversions) |
| audit_logs | Security-relevant actions with IP and details |
| app_settings | Admin-editable non-secret runtime settings |

UUID primary keys everywhere; foreign keys use `ON DELETE CASCADE` for user-owned data. Indexes cover user and created-at lookups, conversion status and document type, usage by period, and audit action and time.

## Row-level security (Supabase)

The API enforces per-user isolation in every query. If you also expose tables through Supabase's REST API, enable RLS as defence in depth. The backend connects with a service role that bypasses RLS.

```sql
alter table documents enable row level security;
create policy "own documents" on documents for all using (user_id = auth.uid());
-- repeat for conversions, forms, publications, integrations, subscriptions, payments, usage_records, profiles
```

## Backups

Use Supabase point-in-time recovery or managed-Postgres daily snapshots (≥7-day retention), plus storage bucket versioning for uploads. Test a restore quarterly.
