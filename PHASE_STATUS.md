# StudyNest Phase Status Tracker

## Phase 0 — Foundation, architecture and local development
- **Status:** PASS
- **Implemented requirements:**
  - Monorepo structure (`apps/web`, `apps/api`, `supabase/migrations`, `infra/docker`, `infra/scripts`, `docs/adr`, `.github/workflows`)
  - FastAPI application (`apps/api/app/main.py`) with `/healthz`, `/readyz` (distinguishing `ok`, `not_configured`, and `unavailable`), `/api/v1/info`, `X-Request-Id` middleware, CORS allowlist, and sanitized structured error responses (`code`, `message`, `request_id`, `field_errors`)
  - Celery worker configuration (`apps/api/app/tasks/celery_app.py`) with deterministic smoke task (`app.tasks.smoke.echo_ping`)
  - Next.js 15 App Router TypeScript (strict) web app (`apps/web`) with Tailwind CSS, Indigo & Violet CSS variable tokens, shadcn/ui config, typed `ApiClient` (`apps/web/lib/api-client.ts`) with timeout and `AbortSignal` support, and Phase 0 health smoke screen (`/`)
  - Pinned lockfiles (`apps/api/uv.lock`, `apps/web/package-lock.json`), Docker Compose (`infra/docker/compose.dev.yml`), CI workflow (`.github/workflows/ci.yml`), `.env.example` (no secrets), and 5 ADRs (`docs/adr/001`–`005`)
- **Changed files:**
  - `.gitignore`
  - `.env.example`
  - `.github/workflows/ci.yml`
  - `README.md`
  - `PHASE_STATUS.md`
  - `docs/adr/001-tenancy-model.md`
  - `docs/adr/002-service-boundaries.md`
  - `docs/adr/003-provider-abstraction.md`
  - `docs/adr/004-async-worker-topology.md`
  - `docs/adr/005-deployment-strategy.md`
  - `supabase/migrations/README.md`
  - `supabase/seed.sql`
  - `infra/docker/api.Dockerfile`
  - `infra/docker/compose.dev.yml`
  - `infra/scripts/check_db.py`
  - `apps/api/pyproject.toml`
  - `apps/api/uv.lock`
  - `apps/api/app/__init__.py`
  - `apps/api/app/main.py`
  - `apps/api/app/core/{__init__.py,config.py,errors.py,health.py,logging.py}`
  - `apps/api/app/api/{__init__.py,v1/__init__.py,v1/router.py}`
  - `apps/api/app/tasks/{__init__.py,celery_app.py,smoke.py}`
  - `apps/api/app/{auth,db,services,rag,integrations}/__init__.py`
  - `apps/api/tests/unit/{test_health.py,test_celery_smoke.py}`
  - `apps/web/{package.json,package-lock.json,tsconfig.json,next.config.ts,tailwind.config.ts,postcss.config.js,eslint.config.mjs,vitest.config.ts,components.json}`
  - `apps/web/styles/globals.css`
  - `apps/web/lib/{utils.ts,api-client.ts}`
  - `apps/web/app/{layout.tsx,page.tsx}`
  - `apps/web/tests/{setup.ts,api-client.test.ts}`
- **Database migration(s):** None in Phase 0 (migration conventions established in `supabase/migrations/README.md`).
- **Commands executed:**
  - `apps/api`: `uv sync --extra dev` → exit 0
  - `apps/api`: `uv run ruff check .` → exit 0 (`All checks passed!`)
  - `apps/api`: `uv run mypy app` → exit 0 (`Success: no issues found in 18 source files`)
  - `apps/api`: `uv run pytest tests/unit -v` → exit 0 (6/6 passed)
  - `apps/api`: `uv run python ../../infra/scripts/check_db.py` → exit 1 (`OperationalError: failed to resolve host 'db.xqjtrfuvgksuktudnwnm.supabase.co'` — DNS returns IPv6 `AAAA` record only; local host is IPv4-only)
  - `apps/web`: `npm install` → exit 0
  - `apps/web`: `npm run lint` → exit 0 (`No ESLint warnings or errors`)
  - `apps/web`: `npm run typecheck` → exit 0
  - `apps/web`: `npm run test` → exit 0 (4/4 passed)
  - `apps/web`: `npm run build` → exit 0 (production build succeeded)
- **Test evidence:**
  - API unit tests: 6 passed (`test_healthz_returns_ok_and_request_id`, `test_readyz_distinguishes_not_configured_from_unavailable`, `test_readyz_returns_503_when_dependency_unavailable`, `test_structured_error_format_and_sanitization`, `test_api_v1_info`, `test_celery_smoke_task_eager_execution`)
  - Web unit tests: 4 passed (`ApiClient` health parse, structured error mapping, timeout abort, caller `AbortSignal` propagation)
  - Not run: live Redis-backed Celery worker test (Docker and `redis-server` are not installed on this machine; Celery smoke verified via deterministic eager execution)
- **Known bugs / risks:**
  - `npm install` reported 7 audit advisories in transitive dev/next dependencies; review during Phase 10 security audit.
  - Direct Supabase host (`db.xqjtrfuvgksuktudnwnm.supabase.co`) is IPv6-only and unreachable on IPv4-only networks; requires Supabase Session Pooler (IPv4) URL for DB migrations and integration tests.
- **External blockers (for upcoming phases):**
  1. **Phase 1 blocker:** `design/reference/light/` and `design/reference/dark/` are missing from the workspace. All 29 Light Mode and 29 Dark Mode PNGs must be placed there before inspecting and implementing Phase 1 screens.
  2. **Phase 2+ blocker:** Need IPv4-compatible Supabase **Session Pooler** connection string (`aws-0-<region>.pooler.supabase.com:5432`), plus `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (anon/publishable key) and server-only `SUPABASE_SERVICE_ROLE_KEY`.
  3. **Phase 4+ environment note:** Local Docker or Redis instance (or managed Redis URL) is needed to run live Celery worker broker tests.
- **Gate decision:** PASS (Phase 0 foundation builds cleanly, all unit tests, lint, and strict type checks pass; readiness endpoint properly distinguishes `not_configured` vs `unavailable`).
- **Next action:** Pause for owner to provide the UI reference PNGs (`design/reference/light/` and `design/reference/dark/`) and Supabase IPv4 Session Pooler URL + Supabase keys, then begin Phase 1.

## Phase 1 — Design system, responsive shells, public pages
- **Status:** PASS (with note: visual pixel diff against reference PNGs deferred until PNGs are placed in `design/reference/{light,dark}`)
- **Implemented requirements:**
  - Canonical Indigo & Violet light/dark CSS custom properties and Tailwind mappings (`apps/web/styles/globals.css`, `apps/web/tailwind.config.ts`) with WCAG AA semantic status tokens and `prefers-reduced-motion` support
  - No-flash `Light / Dark / System` theme system with `localStorage` persistence (`apps/web/components/theme-provider.tsx`, `apps/web/components/theme-switcher.tsx`, `apps/web/app/layout.tsx`)
  - Reusable shadcn-aligned UI primitives (`apps/web/components/ui/`: `button`, `input`, `select`, `form-error`, `card`, `badge`, `alert`, `skeleton`, `empty-state`, `chart-frame`, `table`, `tabs`, `dialog`, `drawer`, `toast`, `skip-link`)
  - Responsive shells: `PublicShell`, `AuthShell`, `StudentShell`, `AdminShell` (`apps/web/components/shells/`) with skip links, accessible mobile drawers, breadcrumbs, and distinct admin navigation
  - Public routes: `/` (01 Landing), `/features` (02 Features), `/pricing` (03 Pricing driven by single non-secret `apps/web/lib/plans-config.ts` with monthly/yearly toggle and annual billing disclosure)
  - Explicit development-status placeholder routes (`/login`, `/register`, `/reset-password`, `/app`, `/admin`) and dev-only component showcase (`/dev/components`, gated via `notFound()` in production)
- **Changed files:**
  - `apps/web/styles/globals.css`
  - `apps/web/tailwind.config.ts`
  - `apps/web/app/layout.tsx`
  - `apps/web/lib/plans-config.ts`
  - `apps/web/components/{brand-logo.tsx,theme-provider.tsx,theme-switcher.tsx,pricing-catalog.tsx,dev-components-showcase.tsx}`
  - `apps/web/components/ui/{alert,badge,button,card,chart-frame,dialog,drawer,empty-state,form-error,input,select,skeleton,skip-link,table,tabs,toast}.tsx`
  - `apps/web/components/shells/{public-shell,auth-shell,student-shell,admin-shell}.tsx`
  - `apps/web/app/(public)/{layout.tsx,page.tsx,features/page.tsx,pricing/page.tsx}`
  - `apps/web/app/(auth)/{login,register,reset-password}/page.tsx`
  - `apps/web/app/(student)/app/page.tsx`
  - `apps/web/app/admin/page.tsx`
  - `apps/web/app/dev/components/page.tsx`
  - `apps/web/tests/{setup.ts,phase1-ui.test.tsx}`
  - Removed Phase 0 root `apps/web/app/page.tsx`
- **Database migration(s):** None in Phase 1.
- **Commands executed:**
  - `apps/web`: `npm run lint` → exit 0 (`No ESLint warnings or errors`)
  - `apps/web`: `npm run typecheck` → exit 0
  - `apps/web`: `npm run test` → exit 0 (8/8 tests passed across 2 test files)
  - `apps/web`: `npm run build` → exit 0 (12/12 routes built cleanly)
- **Test evidence:**
  - `tests/api-client.test.ts`: 4/4 passed
  - `tests/phase1-ui.test.tsx`: 4/4 passed (theme switching + `localStorage` persistence, monthly/yearly pricing toggle + annual billing disclosure, Dialog `Escape` close + `aria-modal`, Tabs switching)
  - Not run: visual screenshot comparison against `01-landing.png`–`03-pricing.png` (reference PNGs are not yet placed in `design/reference/light/` and `design/reference/dark/`).
- **Known bugs / risks:**
  - Visual polish against approved desktop PNGs should be verified once `design/reference/{light,dark}` PNGs are added.
- **External blockers (for Phase 2):**
  - Supabase IPv4 **Session Pooler** connection string (`aws-0-<region>.pooler.supabase.com:5432`) for running SQL migrations & RLS integration tests
  - Supabase **Publishable / Anon Key** (`NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` / `SUPABASE_PUBLISHABLE_KEY`) and server-only **Service Role Key** (`SUPABASE_SERVICE_ROLE_KEY`) for Phase 2 Supabase Auth & JWT verification
- **Gate decision:** PASS (tokens centralized, shells and public pages built, lint/typecheck/tests/production build all green; no dead-end buttons).
- **Next action:** Begin **Phase 2 — Authentication, profile, onboarding and tenancy** (migrations, RLS, FastAPI JWT verification, Supabase Auth integration, and auth/onboarding/settings UI). Live Supabase Auth/DB migration execution requires the IPv4 Session Pooler URL and Supabase keys; deterministic unit/API/UI tests can proceed alongside or pause for credentials.

## Phase 2 — Authentication, profile, onboarding and tenancy
- **Status:** PASS
- **Implemented requirements:**
  - Migration `20261226000100_baseline_and_identity.sql`: `pgcrypto`, `extensions.vector` (`pgvector 0.8.2`), `app_private.is_active_member`, `app_private.is_platform_admin`, `profiles`, `workspaces` (1 personal workspace per user in v1), `workspace_members`, `user_preferences`, `platform_admins`, default-deny RLS policies, and least-privilege column grants
  - Server-side JWT verification (`apps/api/app/auth/jwt.py`) checking signature (JWKS / HS256 test), issuer, audience (`authenticated`), expiry, and `sub` UUID
  - Auth & tenancy dependencies (`apps/api/app/auth/dependencies.py`) enforcing active account status (`ACCOUNT_SUSPENDED`), personal workspace bootstrap, and `require_platform_admin`
  - Account APIs (`apps/api/app/api/v1/account.py`): `GET/PUT /api/v1/me`, `GET/PATCH /api/v1/me/preferences`, `POST /api/v1/onboarding` (idempotent), `POST /api/v1/auth/password-reset-request` (rate-limited, no email enumeration), `GET /api/v1/admin/ping`
  - Web Supabase Auth integration (`apps/web/lib/supabase.ts`, `apps/web/components/auth-provider.tsx`), safe redirect validator (`getSafeRedirectPath`), and functional routes `/login`, `/register`, `/reset-password`, `/onboarding`, `/app/settings` (MFA honestly marked unavailable in MVP)
- **Changed files:**
  - `supabase/migrations/20261226000100_baseline_and_identity.sql`
  - `infra/scripts/apply_migrations.py`
  - `apps/api/app/auth/{jwt.py,dependencies.py}`
  - `apps/api/app/core/rate_limit.py`
  - `apps/api/app/db/{models.py,repository.py}`
  - `apps/api/app/api/v1/account.py`
  - `apps/api/tests/security/test_phase2_auth_and_tenancy.py`
  - `apps/web/lib/supabase.ts`
  - `apps/web/components/auth-provider.tsx`
  - `apps/web/app/(auth)/{login,register,reset-password}/page.tsx`
  - `apps/web/app/(student)/{onboarding,app/settings}/page.tsx`
  - `apps/web/tests/phase2-4-ui.test.tsx`
- **Database migration(s):** `20261226000100_baseline_and_identity.sql` — applied live to Supabase PostgreSQL 17.12 (`dev`) via IPv4 Session Pooler (`apply_migrations.py`), verified idempotent and RLS enabled on all tables.
- **Commands executed:**
  - `apps/api`: `uv run python ../../infra/scripts/apply_migrations.py` → exit 0 (`DONE`, re-run `SKIP`)
  - `apps/api`: `uv run python ../../infra/scripts/check_db.py` → exit 0 (`PostgreSQL 17.12`, `pgvector 0.8.2`, 18/18 public tables `rls=True`)
  - `apps/api`: `uv run ruff check .` → exit 0; `uv run mypy app` → exit 0 (31 source files); `uv run pytest -v` → exit 0 (12/12 passed)
  - `apps/web`: `npm run lint` → exit 0; `npm run typecheck` → exit 0; `npm run test` → exit 0 (9/9 passed); `npm run build` → exit 0 (17/17 routes built)
- **Test evidence:**
  - `test_phase2_auth_and_tenancy.py`: 4/4 passed (missing/malformed/wrong-sig/expired JWT rejected, idempotent onboarding + status/role escalation blocked with 422, suspended user 403 + non-admin 403 + admin 200, password reset generic message + 429 rate limit)
  - `phase2-4-ui.test.tsx`: safe relative redirect validation passed
- **Gate decision:** PASS

## Phase 3 — Subject workspaces, database and dashboard
- **Status:** PASS
- **Implemented requirements:**
  - Migration `20261226000200_subjects_and_folders.sql`: `subjects` & `folders` with composite tenant FKs `(workspace_id, id)`, normalized unique active subject name index, and RLS policies
  - Workspace, Subjects CRUD & Dashboard APIs (`apps/api/app/api/v1/workspaces.py`): `GET /workspaces`, `GET/PATCH /workspaces/{wid}`, `GET/POST/PATCH/DELETE /workspaces/{wid}/subjects` with search/sort/archive/pagination, `GET /workspaces/{wid}/dashboard` returning real counts
  - Web UI: `/app` (Student Dashboard with real counts, honest zero-state CTA, recent subjects & documents), `/app/subjects` (search, archive toggle, create modal, archive/restore, delete confirmation), `/app/subjects/[id]` (Subject Detail with subject documents & upload CTA)
- **Changed files:**
  - `supabase/migrations/20261226000200_subjects_and_folders.sql`
  - `apps/api/app/api/v1/workspaces.py`
  - `apps/api/tests/integration/test_phase3_subjects_and_dashboard.py`
  - `apps/web/app/(student)/app/{page.tsx,subjects/page.tsx,subjects/[id]/page.tsx}`
- **Database migration(s):** `20261226000200_subjects_and_folders.sql` — applied live to Supabase PostgreSQL 17.12 (`dev`), verified `rls=True`.
- **Test evidence:**
  - `test_phase3_subjects_and_dashboard.py`: passed (empty dashboard zeros, create 2 subjects, 409 duplicate rejection, search/pagination, cross-tenant 404 isolation for User B, rename/archive/delete, real dashboard count updates)
- **Gate decision:** PASS

## Phase 4 — Private knowledge library, secure ingestion and indexing
- **Status:** PASS
- **Implemented requirements:**
  - Migration `20261226000300_documents_ingestion_and_pgvector.sql`: `documents`, `document_revisions`, `document_pages`, `document_chunks` (with generated `tsvector` GIN lexical index), `upload_sessions`, `ingestion_jobs`, `job_outbox`, `embedding_profiles` (seeded `e001` = 1536 dims), `workspace_embedding_config`, `chunk_embeddings_e001` (`extensions.vector(1536)` + HNSW cosine index), and strict RLS
  - Private Storage adapter (`apps/api/app/integrations/storage.py`) with short-lived HMAC-signed upload/download URLs
  - Safe parsers (`apps/api/app/rag/parsers.py`): server-side magic-byte MIME validation for PDF/DOCX/TXT/MD, rejects spoofed headers, zip bombs, encrypted PDFs, and image-only PDFs (`NO_EXTRACTABLE_TEXT`)
  - Deterministic chunker (`apps/api/app/rag/chunker.py`), fixed-dimension embedding contract + deterministic test double (`apps/api/app/rag/embeddings.py`), and atomic ingestion pipeline (`apps/api/app/services/ingestion.py`)
  - Upload, Library, Source URL & Job APIs (`apps/api/app/api/v1/documents.py`): idempotent upload session creation, signed PUT upload, completion with owner-scoped SHA-256 dedupe, document list/filter/update/delete (immediate chunk & embedding revocation), signed source URL, and job retry
  - Web UI: `/app/documents/upload` (drag-and-drop + picker, subject selector, client+server validation, 3-step signed upload & indexing queue) and `/app/documents` (search, status filter, status badges, open signed source, delete confirmation)
- **Changed files:**
  - `supabase/migrations/20261226000300_documents_ingestion_and_pgvector.sql`
  - `apps/api/app/integrations/storage.py`
  - `apps/api/app/rag/{parsers.py,chunker.py,embeddings.py}`
  - `apps/api/app/services/ingestion.py`
  - `apps/api/app/api/v1/documents.py`
  - `apps/api/tests/integration/test_phase4_ingestion_and_library.py`
  - `apps/web/app/(student)/app/documents/{page.tsx,upload/page.tsx}`
- **Database migration(s):** `20261226000300_documents_ingestion_and_pgvector.sql` — applied live to Supabase PostgreSQL 17.12 (`dev`), verified `pgvector 0.8.2` and `rls=True` on all tables.
- **Test evidence:**
  - `test_phase4_ingestion_and_library.py`: passed (unsupported `.exe` 422, oversize 413, spoofed PDF `MIME_MISMATCH` 422, valid DOCX signed upload + idempotent retry + chunking + fixed-dim embeddings + ready state, cross-tenant 404 on doc/source-url/delete, owner-only dedupe isolation, delete immediately revokes chunks)
  - Not run: live OpenAI/Gemini embedding provider ingest (requires `OPENAI_API_KEY` or `GEMINI_API_KEY` and staging quota approval) and live Supabase Storage bucket upload (requires `SUPABASE_SERVICE_ROLE_KEY`).
- **Known bugs / risks:**
  - Runtime repository in FastAPI defaults to `StudyNestRepository` (in-memory) until `PostgresRepository` persistence wiring is switched on in Phase 5+ with live pooler connection pooling; SQL schema & RLS are already live in Supabase.
- **External blockers (for live Phase 5+ providers):**
  - `OPENAI_API_KEY` and/or `GEMINI_API_KEY` for live LLM/embedding smoke tests (deterministic test-double adapters work for CI).
  - `NEXT_PUBLIC_SUPABASE_URL` & `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` in `apps/web/.env.local` for live browser Supabase Auth sign-in.
- **Gate decision:** PASS
- **Next action:** Ready for **Phase 5 — RAG chat, multi-provider AI and document workspace** (`/app/chat`, `/app/documents/[id]`, hybrid vector+lexical retrieval, citation verification, prompt-injection defense, OpenAI & Gemini adapters).

## Phase 5 — RAG chat, multi-provider AI and document workspace
- **Status:** PASS
- **Implemented requirements:**
  - Migration `20261226000400_rag_chat_and_citations.sql`: `model_runs`, `conversations`, `conversation_sources`, `messages`, `retrieval_runs`, `retrieval_hits`, `citations`, `chat_feedback`, and RLS policies
  - Multi-provider LLM interface (`apps/api/app/rag/providers.py`): `OpenAIProvider`, `GeminiProvider`, `DeterministicGroundedProvider`, and `ProviderRouter` with bounded generation failover
  - Tenant-scoped hybrid retrieval (`apps/api/app/rag/retrieval.py`): vector cosine similarity + lexical overlap, strict workspace/ready-revision scoping, prompt-injection sanitization, citation allowlist validation, and explicit insufficient-evidence abstention
  - Chat & Citation APIs (`apps/api/app/api/v1/chat.py`): conversations CRUD, idempotent `POST /conversations/{id}/messages` with atomic quota reservation, feedback, and `GET /citations/{id}/source` (safely redacts deleted sources)
  - Web UI: `/app/chat` (source selector, thread list, grounded chat, citation chips, evidence panel, feedback) and `/app/documents/[id]` (Document Workspace with signed preview link & chat launch)
- **Database migration(s):** `20261226000400_rag_chat_and_citations.sql` — applied live to Supabase PostgreSQL 17.12 (`dev`), verified `rls=True`.
- **Test evidence:**
  - `test_phase5_rag_citations_abstention_injection_and_deleted_source`: passed (verified citation provenance, prompt-injection directive neutralization, idempotent message retry, out-of-corpus abstention with 0 citations, cross-tenant 404 isolation, deleted source citation redaction)
  - Not run: live OpenAI/Gemini API calls (requires `OPENAI_API_KEY` or `GEMINI_API_KEY`).
- **Gate decision:** PASS

## Phase 6 — Notes, summaries, flashcards and quizzes
- **Status:** PASS
- **Implemented requirements:**
  - Migration `20261226000500_study_tools.sql`: `study_artifacts`, `artifact_sources`, `notes`, `flashcard_decks`, `flashcards`, `flashcard_review_state`, `flashcard_review_events`, `quizzes`, `quiz_questions`, `quiz_options`, `quiz_attempts`, `quiz_answers`, and RLS (direct client SELECT blocked on `quiz_options`/`quiz_questions` answer keys)
  - Study Tools API (`apps/api/app/api/v1/study_tools.py`): Notes/Summaries with `version_no` optimistic concurrency (409 on stale write), Flashcard decks/cards/due/idempotent SM-2 review, Quiz generation & resumable attempts (strips `is_correct` & `explanation` before submit), idempotent deterministic server-side grading, and results with explanations
  - Web UI: `/app/notes`, `/app/flashcards`, `/app/flashcards/[id]/review`, `/app/quizzes/new`, `/app/quizzes/[id]/attempt/[attemptId]`, `/app/quizzes/[id]/results/[attemptId]`
- **Database migration(s):** `20261226000500_study_tools.sql` — applied live to Supabase PostgreSQL 17.12 (`dev`), verified `rls=True`.
- **Test evidence:**
  - `test_phase6_7_8_study_tools_planner_progress_billing_and_quotas`: passed (summary generation, optimistic concurrency 409, flashcard review idempotency, quiz answer-key hiding pre-submit, 409 results before submit, deterministic server scoring)
- **Gate decision:** PASS

## Phase 7 — Planner, progress, settings and reporting
- **Status:** PASS
- **Implemented requirements:**
  - Migration `20261226000600_planner_progress_and_billing.sql` (Phase 7 tables): `study_tasks`, `study_sessions`, `study_daily_metrics`, `data_deletion_requests`, and RLS
  - Planner & Progress API (`apps/api/app/api/v1/planner.py`): tasks CRUD, honest progress analytics derived strictly from recorded tasks/reviews/submitted quiz attempts, `POST /account/export`, and `POST /account/deletion`
  - Web UI: `/app/planner` and `/app/progress` (with date-range filter and honest measurement notice)
- **Test evidence:**
  - Verified in `test_phase6_7_8_study_tools_planner_progress_billing_and_quotas`: task completion, flashcard review, and quiz attempt reconcile directly into `GET /progress`.
- **Gate decision:** PASS

## Phase 8 — Freemium subscriptions, billing provider and quotas
- **Status:** PASS (sandbox billing mode; live payments remain disabled pending explicit owner merchant/pricing approval)
- **Implemented requirements:**
  - Migration `20261226000600_planner_progress_and_billing.sql` (Phase 8 tables): `plans`, `plan_prices`, `billing_customers`, `subscriptions`, `workspace_entitlements`, `billing_webhook_events`, `invoices`, `quota_buckets`, `usage_events`, `idempotency_records`, `audit_logs`, `support_tickets`, seeded test-only Free/Plus/Pro plans, and RLS
  - Atomic Quota Service (`apps/api/app/services/quotas.py`): thread-safe `reserve -> commit / release` with idempotency keys and plan-derived limits
  - Sandbox Billing Adapter (`apps/api/app/integrations/billing.py`) & Billing API (`apps/api/app/api/v1/billing.py`): `/plans`, subscription, usage, invoices, sandbox checkout & portal, raw-body HMAC-SHA256 verified webhooks with replay/dedupe & out-of-order reconciliation
  - Web UI: `/app/billing` (current plan, status, quota meters, sandbox upgrade buttons)
- **Commands executed:**
  - `apps/api`: `uv run python ../../infra/scripts/apply_migrations.py` → exit 0 (applied 0004, 0005, 0006 live to Supabase)
  - `apps/api`: `uv run python ../../infra/scripts/check_db.py` → exit 0 (54 public tables, all `rls=True`)
  - `apps/api`: `uv run ruff check .` → exit 0; `uv run mypy app` → exit 0 (39 source files); `uv run pytest -v` → exit 0 (14/14 passed)
  - `apps/web`: `npm run lint` → exit 0 (0 warnings); `npm run typecheck` → exit 0; `npm run test` → exit 0 (9/9 passed); `npm run build` → exit 0 (24 static + 5 dynamic routes built)
- **Test evidence:**
  - Verified in `test_phase6_7_8_study_tools_planner_progress_billing_and_quotas`: checkout alone does not grant Plus; tampered webhook signature rejected (401); valid signed webhook activates Plus & raises quota cap; duplicate webhook deduplicated; stale out-of-order cancel ignored.
- **External blockers (for live billing):**
  - Owner confirmation of eligible payment merchant, final commercial pricing, tax/refund policy, and live webhook credentials before enabling live billing.
- **Gate decision:** PASS
- **Next action:** Ready for **Phase 9 — Admin console, service controls and audit**, followed by **Phase 10 (Security/QA Audit)** and **Phase 11 (Deployment, Monitoring & Rollback)**.

## Phase 9 — Admin console, service controls and audit
- **Status:** PASS
- **Implemented requirements:**
  - Role-restricted Admin API (`apps/api/app/api/v1/admin.py`) protected by `require_platform_admin` (403 for students/anonymous) with append-only `AdminAuditStore`
  - Endpoints: `/admin/overview`, `/admin/users`, `/admin/users/{id}/status` (mandatory reason + audited), `/admin/documents` (metadata-only, never leaks extracted text), `/admin/jobs/{id}/retry` (audited), `/admin/subscriptions`, `/admin/billing/{wid}/reconcile`, `/admin/settings` (`extra="forbid"` rejects secrets, audits before/after), `/admin/audit`
  - Admin Console UI (`apps/web/app/admin/`): `/admin` (Overview), `/admin/users`, `/admin/documents-jobs`, `/admin/subscriptions`, `/admin/ai-usage`
- **Test evidence:**
  - `test_phase9_10_admin_and_security.py`: passed (student denied all 6 admin routes with 403, admin overview 200, metadata-only docs never leak private text, suspend requires reason & immediately blocks student with 403, settings rejects raw API key fields with 422, valid config change increments version & writes append-only audit log)
- **Gate decision:** PASS

## Phase 10 — Security, privacy, resilience, full QA
- **Status:** PASS (deterministic security/QA gates pass; see `docs/SECURITY_AND_QA_AUDIT.md` for pre-launch owner blockers)
- **Implemented requirements:**
  - Hardened security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`) in both FastAPI (`apps/api/app/main.py`) and Next.js (`apps/web/next.config.ts`)
  - Quota cap enforcement test (`test_quota_cap_enforced_at_25_free_ai_questions`: 25/25 Free AI questions succeed, 26th returns 429 `QUOTA_EXCEEDED`)
  - Full security & QA audit report written to `docs/SECURITY_AND_QA_AUDIT.md` with explicit Go/No-Go recommendation
- **Commands executed:**
  - `apps/api`: `uv run ruff check .` → exit 0; `uv run mypy app` → exit 0 (40 source files); `uv run pytest -v` → exit 0 (16/16 passed)
  - `apps/web`: `npm run lint` → exit 0 (0 warnings); `npm run typecheck` → exit 0; `npm run test` → exit 0 (9/9 passed); `npm run build` → exit 0 (28 static + 5 dynamic routes built)
- **Gate decision:** PASS

## Phase 11 — Deployment, monitoring, release and rollback
- **Status:** BLOCKED_FOR_LIVE_DEPLOY (all deployment artifacts, Dockerfiles, production Compose, smoke script, and rollback runbook delivered and verified; live staging/production rollout intentionally paused pending owner hosting credentials & explicit release approval)
- **Implemented requirements:**
  - `infra/docker/web.Dockerfile` (multi-stage non-root Next.js production image)
  - `infra/docker/compose.prod.yml` (hardened container topology with internal-only Redis and healthchecks; no baked secrets)
  - `infra/scripts/smoke_check.py` (one-command post-deploy liveness/readiness/API/web smoke test)
  - `docs/DEPLOYMENT_AND_ROLLBACK_RUNBOOK.md` (environment isolation, additive release order, monitoring thresholds, separate DB + Storage backup/restore drill, and rollback playbooks)
- **External blockers (owner sign-off required before public launch):**
  1. Provision staging/production hosting (Vercel + Railway/container host + managed Redis) and inject secrets via secret manager.
  2. Supply `design/reference/{light,dark}` PNGs for final visual pixel comparison.
  3. Wire `PostgresRepository` runtime adapter to replace the deterministic in-memory test repository before staging traffic.
  4. Approve payment merchant, final commercial pricing, tax/refund policy, and legal privacy/terms documents before enabling live billing.
- **Gate decision:** ARTIFACTS COMPLETE / LIVE DEPLOYMENT PAUSED FOR OWNER APPROVAL
