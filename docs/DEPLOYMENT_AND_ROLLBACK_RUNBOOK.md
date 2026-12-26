# StudyNest — Deployment, Monitoring & Rollback Runbook (Phase 11)

> **Release Status:** Staging and production deployments have **NOT** been executed in this session. Live deployment and live billing activation require explicit owner approval and provisioned hosting/provider credentials.

## 1. Environment Isolation
Maintain separate instances and credentials for `development`, `staging`, and `production`:
- **Web (`apps/web`):** Vercel (or containerized via `infra/docker/web.Dockerfile`), HTTPS only, strict `ALLOWED_ORIGINS`.
- **API, Worker & Scheduler (`apps/api`):** Railway or managed container host using `infra/docker/api.Dockerfile` and `infra/docker/compose.prod.yml`.
- **Database, Auth & Storage:** Dedicated Supabase project per environment; use IPv4 Session Pooler (`DATABASE_MIGRATION_URL`) for migrations and pooled connections for runtime.
- **Redis:** Managed private Redis per environment (never exposed to the public internet).
- **AI & Billing Secrets:** Stored strictly in secret manager; never committed to Git or exposed via `NEXT_PUBLIC_*`.

## 2. Release Order
1. **Verify CI:** `.github/workflows/ci.yml` green (API `ruff`, `mypy`, `pytest`; Web `lint`, `typecheck`, `vitest`, `next build`).
2. **Pre-Release Backup:** Verify Supabase automated backup / PITR restore point before applying migrations.
3. **Apply Additive Migrations:** Run `uv run python infra/scripts/apply_migrations.py` against target `DATABASE_MIGRATION_URL`, then verify `uv run python infra/scripts/check_db.py` confirms all public tables have `rls=True`.
4. **Deploy API & Workers:** Roll out matching schema-compatible immutable image; drain previous Celery workers gracefully (`SIGTERM`).
5. **Deploy Web:** Deploy Next.js build pointing to the verified API origin.
6. **Smoke Test:** Run `SMOKE_API_BASE_URL=https://... SMOKE_WEB_BASE_URL=https://... uv run python infra/scripts/smoke_check.py`.

## 3. Monitoring & Alert Thresholds
- **Liveness/Readiness:** Poll `/healthz` and `/readyz` every 30s; alert on consecutive 503s.
- **Ingestion Queue:** Alert on failed job rate > 5% or queue age > 5 minutes.
- **AI Spend & Errors:** Alert at 75% and 95% of `AI_MONTHLY_COST_CAP_USD` and on provider 5xx rate > 3%.
- **Billing Webhooks:** Alert immediately on signature verification spikes or reconciliation failures.
- **Backups:** Remember Supabase DB backups do **not** include Supabase Storage blobs — schedule separate object storage replication/backup and run quarterly non-production restore drills.

## 4. Rollback Procedures
- **Web / API Regression:** Revert to previous immutable deployment/image tag; keep backward-compatible additive DB migrations in place; re-run `smoke_check.py`.
- **Worker Regression:** Pause new ingestion acceptance via admin settings/feature flag, drain active tasks, roll back worker image, and reconcile stuck jobs without deleting in-flight records.
- **Migration Issue:** Prefer forward corrective migration; never run destructive rollbacks on live customer data without owner approval and data-loss assessment.
- **Billing Mismatch:** Disable checkout, retain raw verified webhook records, reconcile against authoritative provider state.
- **Security / Tenant Leakage:** Immediately disable affected endpoints, rotate compromised credentials, preserve sanitized audit logs, and execute incident response before reopening.
