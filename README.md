# StudyNest

Multi-tenant AI study workspace and Retrieval-Augmented Generation (RAG) SaaS.

## Stack
- **Web:** Next.js (App Router), TypeScript (strict), Tailwind CSS, shadcn/ui
- **API & Workers:** Python 3.12, FastAPI, Pydantic v2, Celery, Redis
- **Data, Auth & Storage:** Supabase PostgreSQL + `pgvector`, Supabase Auth, private Supabase Storage
- **AI Providers:** Configurable OpenAI and Google Gemini adapters

## Repository Structure
- `apps/web` — Next.js frontend (public, auth, student, admin)
- `apps/api` — FastAPI REST API (`/api/v1`), RAG services, and Celery workers
- `supabase/migrations` — Ordered SQL schema & RLS migrations
- `infra/docker` — Local Docker Compose and container definitions
- `docs/adr` — Architecture Decision Records
- `design/reference/{light,dark}` — Approved 29-screen UI reference PNGs (excluded from production bundles)

See [Phase A persistence, security and release checks](docs/PHASE_A_VERIFICATION.md) before connecting a database or deploying workers.

## Local Development

### 1. Environment variables
Copy `.env.example` to `.env` (for API/worker) and configure `apps/web/.env.local` for browser-safe `NEXT_PUBLIC_*` variables. Never commit `.env` files.

### 2. API & Worker
```sh
cd apps/api
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 8000
```

Run tests and quality checks:
```sh
cd apps/api
uv run ruff check .
uv run mypy app
uv run pytest tests -q
```

### 3. Web
```sh
cd apps/web
npm ci
npm run dev
```

Run tests, lint, typecheck, and build:
```sh
cd apps/web
npm run lint
npm run typecheck
npm run test
npm run build
```

### 4. Local Docker Orchestration (API + Worker + Scheduler + Redis)
```sh
docker compose -f infra/docker/compose.dev.yml up -d
docker compose -f infra/docker/compose.dev.yml ps
docker compose -f infra/docker/compose.dev.yml logs --tail=100
```

## Architecture Decisions
See [`docs/adr/`](./docs/adr/). Progress and phase gate verification are tracked in [`PHASE_STATUS.md`](./PHASE_STATUS.md).
