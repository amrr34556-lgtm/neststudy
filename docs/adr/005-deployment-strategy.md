# ADR-005: Deployment Environments and Release Isolation

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
StudyNest requires strict separation between local development, staging, and production across web, API, workers, database, storage, AI keys, and billing.

## Decision
1. **Hosting Targets:** Next.js web on Vercel; FastAPI API, Celery workers, and Celery beat scheduler containerized (Docker) on Railway or equivalent managed container platform; Supabase managed PostgreSQL + Auth + Storage; managed Redis.
2. **Environment Isolation:** Distinct Supabase projects, Redis instances/namespaces, AI provider keys/budgets, and billing sandbox vs. live credentials per environment.
3. **Migration Policy:** All schema changes are numbered SQL migrations under `supabase/migrations/` (`YYYYMMDDHHMMSS_description.sql`), reviewed and applied additively before deploying dependent code. Every migration documents its rollback or forward-fix strategy.
4. **Release Gate:** No live payment activation or public production launch without explicit owner approval and green E2E/security gates.

## Consequences
- Zero risk of test scripts resetting staging/production data or leaking sandbox traffic into live billing.
