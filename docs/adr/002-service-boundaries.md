# ADR-002: Service Boundaries and Trust Architecture

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
StudyNest combines a responsive web frontend, authenticated business logic, RAG retrieval, asynchronous document ingestion, and billing webhooks.

## Decision
1. **Modular Monorepo:** One repository containing `apps/web` (Next.js App Router, TypeScript strict mode, Tailwind CSS, shadcn/ui), `apps/api` (FastAPI, Pydantic, Celery workers), `supabase/migrations`, and `infra/`.
2. **API as Single Business Boundary:** All business endpoints live under `/api/v1` in FastAPI. OpenAPI serves as the HTTP contract. Root probes `/healthz` and `/readyz` are exposed outside `/api/v1`.
3. **Trust Boundaries:**
   - Browser communicates with Supabase Auth for session establishment and with FastAPI (sending verified Bearer JWT) for all business operations.
   - Browser NEVER receives `SUPABASE_SERVICE_ROLE_KEY`, database credentials, Redis URLs, AI provider API keys, or billing secrets.
   - Direct file uploads use short-lived, scope-limited signed upload URLs issued by FastAPI after quota reservation.
4. **Structured Errors:** All API errors return `{ "code": "...", "message": "...", "request_id": "...", "field_errors": ... }` with sanitized messages and no internal stack traces.

## Consequences
- Centralized authorization, quota accounting, and audit logging in FastAPI.
- Single API deployment + independently scalable Celery workers avoid microservice overhead at launch.
