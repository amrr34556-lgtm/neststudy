# StudyNest — Complete Project Deep Audit & Quality Inspection Report

**Audit Date:** 2026-12-26  
**Mode:** Read-Only Deep Audit (zero source files modified)  
**Scope:** Full monorepo (`apps/web`, `apps/api`, `supabase/migrations`, `infra/`, `docs/`, `.github/workflows/`)

---

## 1. Executive Summary

StudyNest has a well-structured monorepo foundation, a clean Indigo & Violet light/dark design system, 54 live Supabase PostgreSQL 17.12 tables with `pgvector 0.8.2` and `rls=True` across every table, 16 passing backend tests, 9 passing frontend tests, and a clean 33-route Next.js production build.

However, **the application is NOT production-ready** and has **4 critical (P0) architectural gaps** that directly affect real persistence, retrieval quality, background processing, and route protection:

1. **In-Memory Runtime Stores (Data Loss on Restart):** Although all 54 database tables and RLS policies are pushed live to Supabase, the FastAPI runtime (`apps/api/app/main.py:78-90`) uses in-memory Python dictionaries (`StudyNestRepository`, `ChatStore`, `StudyToolsStore`, `PlannerStore`, `QuotaService`, `AdminAuditStore`, `InMemoryStorageAdapter`, `SandboxBillingAdapter`). Every API restart wipes all runtime state.
2. **Non-Semantic Hash Embeddings:** `apps/api/app/main.py:82` wires `DeterministicEmbeddingProvider()` (SHA-256 pseudo-vectors) rather than real OpenAI or Gemini embeddings, so vector similarity in `retrieval.py` is non-semantic and relies primarily on lexical overlap.
3. **Synchronous Document Ingestion:** `apps/api/app/api/v1/documents.py:278-286` runs `run_ingestion_job(...)` synchronously inside the HTTP request rather than dispatching to Celery via `job_outbox`.
4. **Missing Next.js Server-Side Auth Middleware:** No `apps/web/middleware.ts` exists to redirect unauthenticated requests away from `/app/*` and `/admin/*` before rendering.

Additionally, several backend APIs already exist (note editing, subject renaming, document rename/move/retry, manual flashcard creation, account export/deletion, billing portal/invoices, admin audit viewer) but are **not yet wired into the frontend UI**, and **7 npm dependency advisories** (2 critical, 3 high, 2 moderate) exist in `apps/web`.

---

## 2. Project Architecture

| Layer | Technology & Key Files | Current Runtime State |
|---|---|---|
| **Frontend** | Next.js 15.5.31 (App Router), React 19, TypeScript strict, Tailwind CSS 3.4.17, Lucide React (`apps/web/`) | 28 static + 5 dynamic routes; running on `http://localhost:3000`. |
| **Backend API** | Python 3.12, FastAPI, Pydantic v2, Uvicorn (`apps/api/app/`) | Mounted under `/api/v1` + `/healthz` & `/readyz`; running on `http://localhost:8000`. |
| **Database** | Supabase PostgreSQL 17.12 + `pgvector 0.8.2` (`supabase/migrations/20261226000100`–`000600`) | 54 public tables live with `rls=True`; **NOT YET WIRED** to runtime FastAPI repositories. |
| **Auth** | Supabase Auth (`@supabase/supabase-js`) + FastAPI `JwtVerifier` (`apps/api/app/auth/jwt.py`) | JWKS verification implemented; live sign-up/login **NOT VERIFIED** end-to-end in browser. |
| **AI Providers** | `GeminiProvider` (`gemini-3-flash-preview`, `MEDIUM` thinking), `OpenAIProvider`, `DeterministicGroundedProvider` | Live Gemini chat generation **VERIFIED** via `smoke_gemini.py`; embeddings still mock. |
| **Storage & Jobs** | `InMemoryStorageAdapter` (`storage.py`), Celery (`celery_app.py`, `smoke.py`) | Local HMAC-signed in-memory storage; Celery broker not running locally (no Redis/Docker). |
| **Billing** | `SandboxBillingAdapter` (`integrations/billing.py`) + `QuotaService` (`services/quotas.py`) | Sandbox HMAC webhook & atomic quotas verified in tests; live merchant disabled. |

---

## 3. Page-by-Page Audit

| Route | File | Status | Key Problems & Required Improvements |
|---|---|---|---|
| `/` | `apps/web/app/(public)/page.tsx` | Working | Uses invalid Tailwind v3 class `shadow-xs` (L152). Sample workspace card is static; keep clearly labeled as illustrative. |
| `/features` | `apps/web/app/(public)/features/page.tsx` | Working | Clean semantic layout; no broken links. |
| `/pricing` | `apps/web/app/(public)/pricing/page.tsx` | Partial | Reads static `lib/plans-config.ts` instead of live `GET /api/v1/plans`. Paid CTAs pass `?plan=&interval=` which `/register` ignores. |
| `/login` | `apps/web/app/(auth)/login/page.tsx` | Partial | Form & safe redirect implemented; live Supabase login **NOT VERIFIED** with real test user. No "Remember me" option. |
| `/register` | `apps/web/app/(auth)/register/page.tsx` | Partial | Ignores `?plan=` and `?interval=` query params from `/pricing`. No `/auth/callback` route for email confirmation PKCE exchange. |
| `/reset-password` | `apps/web/app/(auth)/reset-password/page.tsx` | Incomplete | Only requests reset email; **missing token redemption / set-new-password form** when user arrives from recovery email link. |
| `/onboarding` | `apps/web/app/(student)/onboarding/page.tsx` | Buggy State | `useState(me?.profile.display_name ?? "")` (L19–30) does not sync when `me` loads asynchronously from `AuthProvider`. |
| `/app` | `apps/web/app/(student)/app/page.tsx` | Working | Displays real dashboard counts and honest empty state; recent document items are not clickable links to `/app/documents/[id]`. |
| `/app/subjects` | `apps/web/app/(student)/app/subjects/page.tsx` | Incomplete | Supports Create, Search, Archive, Delete, but **missing Edit/Rename Subject modal** and **missing Sort dropdown** (`sort_by` exists in API). |
| `/app/subjects/[id]` | `apps/web/app/(student)/app/subjects/[id]/page.tsx` | Incomplete | Links to `/app/documents/upload?subjectId=...` (ignored by upload page). Missing subject edit/archive controls, notes/decks/quizzes tabs, and loading skeleton. |
| `/app/documents/upload` | `apps/web/app/(student)/app/documents/upload/page.tsx` | Buggy / Incomplete | Ignores `?subjectId=` query param (L28). Swallows subject load errors (`.catch(() => {})`, L37). Missing Retry button for failed items in queue. |
| `/app/documents` | `apps/web/app/(student)/app/documents/page.tsx` | Incomplete | Missing clickable link to `/app/documents/[id]`, missing Subject filter dropdown, missing Rename/Move modal, and missing Retry button for failed documents. |
| `/app/documents/[id]` | `apps/web/app/(student)/app/documents/[id]/page.tsx` | Minimal | Shows metadata and signed download link, but **no inline PDF.js viewer or extracted-text fallback** and no inline document-scoped chat panel. |
| `/app/chat` | `apps/web/app/(student)/app/chat/page.tsx` | Partial | Works for grounded Q&A and citations, but **no SSE streaming**, **no Stop/Cancel button**, **no delete/rename conversation**, silent `.catch(() => {})` on message fetch (L78), and stacks 3 panels vertically on mobile instead of tabs. Missing `/app/chat/[id]` dynamic route. |
| `/app/notes` | `apps/web/app/(student)/app/notes/page.tsx` | Incomplete | Can create, generate summary, and delete, but **missing Edit/Save UI** (despite `PATCH /artifacts/{id}` with `version_no` concurrency existing). Uses raw `<select>` (L118). Uses `Sparkles` icon (L135). |
| `/app/flashcards` | `apps/web/app/(student)/app/flashcards/page.tsx` | Incomplete | Only supports AI-generated decks; **missing Create Manual Deck, Add/Edit Card, and Delete Deck UI**. Uses raw `<select>` (L74) and `Sparkles` icon (L88). |
| `/app/flashcards/[id]/review` | `apps/web/app/(student)/app/flashcards/[id]/review/page.tsx` | Partial | Reveal & rating work; lacks keyboard shortcuts (`Space` to reveal, `1-4` to rate), loading state, and error display (silent `.catch(() => {})`, L28). |
| `/app/quizzes/new` | `apps/web/app/(student)/app/quizzes/new/page.tsx` | Partial | Generates & launches quiz; missing error banner on failure, missing loading/submitting state on Generate button, uses `Sparkles` icon (L128). |
| `/app/quizzes/[id]/attempt/[attemptId]` | `apps/web/app/(student)/app/quizzes/[id]/attempt/[attemptId]/page.tsx` | Partial | Saves answers and submits cleanly without leaking answer keys; missing submit confirmation dialog, missing loading/error states (`.catch(() => {})`, L32). |
| `/app/quizzes/[id]/results/[attemptId]` | `apps/web/app/(student)/app/quizzes/[id]/results/[attemptId]/page.tsx` | Partial | Shows server score & explanations; missing Retry Quiz button, missing link from source document ID to `/app/documents/[id]`, silent `.catch(() => {})` (L34). |
| `/app/planner` | `apps/web/app/(student)/app/planner/page.tsx` | Partial | Add/complete/delete work; missing Subject assignment selector, missing Edit Task modal, missing overdue visual indicator, and missing calendar/week view toggle. |
| `/app/progress` | `apps/web/app/(student)/app/progress/page.tsx` | Minimal | Shows 4 metric cards; **no Recharts visualizations** yet and silent `.catch(() => {})` (L31). |
| `/app/settings` | `apps/web/app/(student)/app/settings/page.tsx` | Incomplete | Stale `useState` before `me` hydrates (L22–28). **Missing Data Export & Account Deletion UI** (even though `POST /account/export` and `POST /account/deletion` exist). |
| `/app/billing` | `apps/web/app/(student)/app/billing/page.tsx` | Incomplete | Shows plan & quota bars; **missing Invoices table** (`GET /billing/invoices` exists) and **missing Billing Portal button** (`POST /billing/portal` exists). |
| `/admin` | `apps/web/app/admin/page.tsx` | Minimal | Displays 4 overview counts; missing date-range filter and quick links to operational sections. |
| `/admin/users` | `apps/web/app/admin/users/page.tsx` | Unsafe UX | Suspend/Reactivate fires immediately on click with hardcoded reason and **no confirmation modal or reason input** (L55–64). |
| `/admin/documents-jobs` | `apps/web/app/admin/documents-jobs/page.tsx` | Partial | Metadata-only table + Retry button; missing status filter and search input. |
| `/admin/subscriptions` | `apps/web/app/admin/subscriptions/page.tsx` | Partial | Lists subscriptions + Reconcile; missing search/status filter and confirmation feedback toast. |
| `/admin/ai-usage` | `apps/web/app/admin/ai-usage/page.tsx` | Incomplete | Updates cost cap with audit reason; **missing Audit Log table** (`GET /api/v1/admin/audit` exists) and missing token/spend usage metrics. |
| `/dev/components` | `apps/web/app/dev/components/page.tsx` | Working | Properly gated via `notFound()` in production. |

---

## 4. Complete UI/UX Audit

- **Invalid Tailwind v3 Classes:**
  - `apps/web/components/ui/dialog.tsx:51`: `backdrop-blur-xs` does not exist in Tailwind v3.4.17 (no backdrop blur renders). Replace with `backdrop-blur-sm`.
  - `apps/web/app/(public)/page.tsx:152`: `shadow-xs` does not exist in Tailwind v3.4.17. Replace with `shadow-sm`.
- **Component Inconsistency:** `notes/page.tsx:118` and `flashcards/page.tsx:74` render raw `<select>` elements with hand-coded Tailwind classes instead of the shared `<Select>` primitive (`apps/web/components/ui/select.tsx`).
- **Missing Visual Reference Diff:** `design/reference/light/` and `design/reference/dark/` PNGs were never placed in the repository, so pixel/layout parity against the 29 approved mockups is **NOT VERIFIED**.
- **Responsive Gaps (320px–480px):**
  - `/app/chat` stacks all three columns vertically without mobile tabs (`Chat | Sources | Citations`), requiring excessive scrolling to inspect citations.
  - Tables on `/app/documents` and `/admin/*` rely on horizontal scroll (`TableContainer`), which works, but card fallbacks on narrow mobile would improve readability.
- **Missing Loading & Error States:** 6 student/admin pages swallow fetch errors with `.catch(() => {})` instead of rendering `<Alert variant="error">` + retry button or `<Skeleton>` placeholders during initial fetch.

---

## 5. Buttons & Interaction Audit

| Page / Component | Element | Current Behavior | Expected Behavior | Problem | Recommended Fix |
|---|---|---|---|---|---|
| `subjects/[id]/page.tsx:54` | `Upload to Subject` link | Navigates to `/app/documents/upload?subjectId=...` | Pre-selects that subject in upload dropdown | `upload/page.tsx` ignores `subjectId` param | Read `useSearchParams().get("subjectId")` in `upload/page.tsx`. |
| `pricing-catalog.tsx:91` | Paid plan CTA links | Navigates to `/register?plan=...&interval=...` | Preserves chosen plan intent after signup | `register/page.tsx` ignores query params | Read `plan`/`interval` and carry to `/app/billing` post-onboarding. |
| `admin/users/page.tsx:90` | `Suspend` / `Reactivate` button | Immediately calls `POST /admin/users/{id}/status` with hardcoded reason | Opens confirmation dialog requiring admin reason | Destructive action lacks confirmation & real reason | Add `<Dialog>` with required reason input (min 5 chars). |
| `notes/page.tsx` | Note cards | Only shows Delete button | Allows editing & saving note with `version_no` | Backend `PATCH /artifacts/{id}` not wired | Add Edit mode + Save button sending `expected_version_no`. |
| `documents/page.tsx` | Document rows | Shows Open Signed URL & Delete | Also opens Document Workspace, Rename/Move, Retry Failed | Missing links/actions for existing backend routes | Link title to `/app/documents/[id]`; add Rename/Move modal & Retry button. |
| `subjects/page.tsx` | Subject cards | Archive & Delete only | Also Rename/Edit subject metadata | Missing Edit modal for `PATCH /subjects/{id}` | Add Edit button + `<Dialog>` calling `apiClient.updateSubject`. |
| `flashcards/page.tsx` | Deck toolbar | Generate Deck from doc only | Also Create Manual Deck & Add Cards | `POST /decks` & `POST /decks/{id}/cards` unused | Add Create Manual Deck & Manage Cards modal. |
| `quizzes/[id]/attempt/[attemptId]/page.tsx:79` | `Submit Quiz for Grading` | Submits immediately on click | Shows confirmation dialog summarizing unanswered questions | Accidental early submission possible | Wrap submit in `<Dialog>` confirmation. |
| `settings/page.tsx` | Security card | Sign Out only | Also Data Export & Account Deletion request | `POST /account/export` & `/account/deletion` unused | Add Export JSON download & confirmed Deletion request modal. |
| `billing/page.tsx` | Subscription card | Sandbox upgrade buttons only | Also Manage Billing Portal & Invoice history | `POST /billing/portal` & `GET /billing/invoices` unused | Fetch/render invoices table & add Portal button. |
| `reset-password/page.tsx` | Page | Request reset email only | Also handles recovery link token to set new password | Users clicking reset link cannot set new password | Detect Supabase `PASSWORD_RECOVERY` event and render new-password form. |
| `chat/page.tsx:249-265` | Feedback `ThumbsUp`/`ThumbsDown` | Sends vote, no active highlight | Visually highlights selected vote state | Active `feedback_vote` not styled on button | Style active button with `bg-selected text-primary`. |

---

## 6. Icons & AI-Looking Elements Audit

All icons come consistently from `lucide-react` (good — no mixed libraries or unprofessional emojis). However, **`Sparkles` is used 4 times** in generic AI-cliché positions:

| # | File & Line | Current Element | Why It Looks Generic / AI-Template | Action | Recommended Replacement (`lucide-react`) |
|---|---|---|---|---|---|
| 1 | `apps/web/components/shells/auth-shell.tsx:37` | `<Sparkles />` next to "Evidence-backed answers" | Generic AI sparkle cliché on marketing bullet | Replace (Recommended) | `<Quote />` or `<BookOpenCheck />` |
| 2 | `apps/web/app/(student)/app/notes/page.tsx:135` | `<Sparkles />` on `Generate Grounded Summary` | Repetitive AI sparkle on study tool CTA | Replace (Optional) | `<FileText />` or `<ListChecks />` |
| 3 | `apps/web/app/(student)/app/flashcards/page.tsx:88` | `<Sparkles />` on `Generate Deck` | Repetitive AI sparkle on flashcard CTA | Replace (Optional) | `<Layers />` |
| 4 | `apps/web/app/(student)/app/quizzes/new/page.tsx:128` | `<Sparkles />` on `Generate & Start Quiz` | Repetitive AI sparkle on quiz CTA | Replace (Optional) | `<ClipboardCheck />` |
| 5 | `apps/web/app/(public)/page.tsx:134` | `"Illustrative Workspace Preview · Cell Biology"` + `"Grounded Mode"` badge | Static template preview card | Refine (Optional) | Keep honest illustrative label, remove redundant `"Grounded Mode"` badge inside preview card. |

---

## 7. Frontend Audit

- **Missing Route Protection Middleware:** No `apps/web/middleware.ts` exists to guard `/app/*` and `/admin/*` on the server.
- **Async Hydration Bug in Forms:** `onboarding/page.tsx:19-30` and `settings/page.tsx:22-28` initialize `useState` from `me` once on initial render before `AuthProvider` finishes fetching `/api/v1/me`, leaving form fields empty after reload.
- **Unprotected Duplicate Clicks:** `notes/page.tsx`, `flashcards/page.tsx`, `quizzes/new/page.tsx`, `planner/page.tsx`, and `admin/*` do not disable action buttons while mutations are in flight.
- **Missing Route Aliases from PRD:** PRD specifies `/app/chat/[id]` and `/app/notes/[id]` for direct thread/note deep-linking; currently only `/app/chat` and `/app/notes` exist.
- **Recharts Not Installed/Used Yet:** PRD locks Recharts for `/app/progress`; `recharts` is not in `apps/web/package.json` yet, and `ChartFrame` is only rendered in `/dev/components`.

---

## 8. Backend & API Audit

- **P0 — In-Memory Stores Wired in `main.py`:** `StudyNestRepository`, `ChatStore`, `StudyToolsStore`, `PlannerStore`, `QuotaService`, `AdminAuditStore`, `InMemoryStorageAdapter`, and `SandboxBillingAdapter` (`apps/api/app/main.py:78-90`) do not persist to Supabase PostgreSQL or Supabase Storage.
- **P0 — Deterministic Hash Embeddings Only:** `apps/api/app/rag/embeddings.py` only implements `DeterministicEmbeddingProvider` (SHA-256 vectors). No real Gemini (`text-embedding-004` / `gemini-embedding-001`) or OpenAI (`text-embedding-3-small`) embedding adapter is wired yet.
- **P0 — Synchronous Ingestion:** `apps/api/app/api/v1/documents.py:278-286` runs parsing/chunking/embedding inside the HTTP handler instead of dispatching to Celery + `job_outbox`.
- **P1 — Study Tool Generators Bypass LLM Provider:** `study_tools.py` (`generate_summary`, `generate_deck`, `generate_quiz`) slices chunk text deterministically rather than calling `ProviderRouter` (Gemini) with structured JSON schema validation + retry.
- **P1 — Missing Endpoints from PRD Contract:**
  - `POST /api/v1/documents/{id}/revisions` and `POST /api/v1/documents/{id}/reindex`
  - `POST /api/v1/jobs/{id}/cancel`
  - `PATCH/DELETE /api/v1/conversations/{id}` and SSE streaming on `POST /conversations/{id}/messages`
  - `GET/PATCH/DELETE /api/v1/decks/{id}` and `DELETE /api/v1/quizzes/{id}`
  - `POST/PATCH /api/v1/workspaces/{wid}/study-sessions`
  - `POST /api/v1/workspaces/{wid}/support/tickets`
- **P2 — Encapsulation Violation in `admin.py`:** `apps/api/app/api/v1/admin.py` directly accesses private fields (`repo._profiles`, `repo._documents`, `repo._jobs`, `billing._subscriptions`), which will break once backed by PostgreSQL.
- **P2 — `RateLimiter` Is Single-Process In-Memory:** `apps/api/app/core/rate_limit.py` resets on restart and does not share state across multiple API replicas (needs Redis backing in staging/prod).
- **P3 — Deprecation Warnings in Tests:** `apps/api/app/core/errors.py:67` uses `status.HTTP_422_UNPROCESSABLE_ENTITY` (deprecated in Starlette in favor of `HTTP_422_UNPROCESSABLE_CONTENT`).

---

## 9. Database Audit

- **Live Schema Verified (`check_db.py`):** 6 ordered SQL migrations (`20261226000100`–`20261226000600`) applied cleanly to Supabase PostgreSQL 17.12 with `pgvector 0.8.2` and **54/54 public tables with `rls=True`**.
- **Strengths:** Composite tenant FKs `(workspace_id, id)` prevent cross-tenant linking; `app_private.is_active_member()` is non-recursive `SECURITY DEFINER` with `set search_path = ''`; `quiz_options` & `quiz_questions` revoke direct client SELECT so answer keys cannot leak via PostgREST.
- **Gaps Found:**
  1. **No Storage Bucket / `storage.objects` RLS Migration Yet:** Private Supabase Storage bucket creation (`studynest-private`) and `storage.objects` RLS policies are not yet in a SQL migration.
  2. **Embedding Dimension Alignment:** `chunk_embeddings_e001` is fixed at `vector(1536)` for OpenAI `text-embedding-3-small`. If Gemini embeddings (`768` or `3072` dims) are used as primary, a separate profile & table (e.g., `chunk_embeddings_e002`) must be added via migration—never mix dimensions in `e001`.
  3. **Missing `updated_at` Triggers on Later Tables:** Migrations `0004`–`0006` define `updated_at` columns on `conversations`, `study_artifacts`, `notes`, `flashcards`, `study_tasks`, `subscriptions`, `support_tickets` without attaching `app_private.set_updated_at()` triggers.
  4. **Live RLS Negative Tests NOT VERIFIED Against Supabase:** Cross-tenant tests ran against the Python repository, not directly against live Supabase PostgreSQL RLS policies via authenticated JWTs.

---

## 10. Security Audit

| Severity | Finding | Location | Impact & Remediation |
|---|---|---|---|
| **P0** | **7 npm Dependency Vulnerabilities** (2 Critical, 3 High, 2 Moderate) | `apps/web/package-lock.json` | Run `npm audit` detail review and upgrade affected packages before deploying containers. |
| **P1** | **No Server-Side Route Guard Middleware** | `apps/web/` (missing `middleware.ts`) | Unauthenticated users can view `/app/*` and `/admin/*` shells directly. Add Next.js middleware redirecting to `/login?next=...`. |
| **P1** | **Hardcoded Default Signing Secrets Fallback** | `apps/api/app/integrations/storage.py:30`, `main.py:88` | Fallback dev secrets (`dev-local-storage-signing-key`, `sandbox-webhook-signing-secret`) must be rejected at startup when `APP_ENV in ("staging", "production")`. |
| **P1** | **No Content-Security-Policy (CSP) Header** | `apps/web/next.config.ts` | Other security headers (`X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`) are present, but CSP is missing. Add strict CSP before production. |
| **P2** | **Single-Click Admin Suspend Without Step-Up/Reason Dialog** | `apps/web/app/admin/users/page.tsx:55-64` | Increases risk of accidental account suspension and weak audit trails. Require confirmation dialog + explicit reason input. |
| **P2** | **In-Memory Rate Limiter** | `apps/api/app/core/rate_limit.py` | Easily bypassed across multiple API instances or restarts. Move to Redis-backed rate limiting for staging/prod. |
| **Verified OK** | JWT verification (signature/aud/iss/exp), 54/54 RLS tables, prompt-injection sanitization, quiz answer-key isolation, HMAC webhook signature + replay protection, no secrets leaked in logs/client. | `jwt.py`, `retrieval.py`, `study_tools.py`, `billing.py` | Maintain and add live PostgreSQL RLS integration tests. |

---

## 11. Feature Completion Matrix

| Feature | Frontend | Backend | Database | Status | Missing Work |
|---|---|---|---|---|---|
| Public Pages (`/`, `/features`, `/pricing`) | Yes | `/plans` | `plans` | **PARTIALLY COMPLETE** | Fetch live `/plans` on `/pricing`; fix `shadow-xs`. |
| Auth & Onboarding | Yes | Yes | Live RLS | **PARTIALLY COMPLETE** | Password reset redemption UI, `/auth/callback`, `middleware.ts`, `me` hydration sync, live Supabase Auth E2E test. |
| Subjects & Dashboard | Yes | Yes | Live RLS | **PARTIALLY COMPLETE** | Subject Edit/Rename modal, Sort dropdown, PostgreSQL repository wiring. |
| Document Upload & Library | Yes | Yes | Live RLS | **PARTIALLY COMPLETE** | Supabase Storage adapter, Celery async dispatch, real embeddings, `?subjectId=` read, Rename/Move/Retry UI, inline PDF.js viewer. |
| RAG Chat & Citations | Yes | Yes (Gemini live) | Live RLS | **PARTIALLY COMPLETE** | Real semantic embeddings, SSE streaming + cancel, `/app/chat/[id]` route, mobile tabs, PostgreSQL persistence. |
| Notes & Summaries | Partial | Yes | Live RLS | **PARTIALLY COMPLETE** | Edit/Save note UI, LLM-powered summary generation, PostgreSQL persistence. |
| Flashcards & Review | Partial | Yes | Live RLS | **PARTIALLY COMPLETE** | Manual deck/card CRUD UI, LLM-powered card generation, keyboard shortcuts, PostgreSQL persistence. |
| Quizzes & Grading | Yes | Yes | Live RLS | **PARTIALLY COMPLETE** | LLM-powered quiz generation, submit confirmation modal, Retry button on results, PostgreSQL persistence. |
| Study Planner & Progress | Partial | Yes | Live RLS | **PARTIALLY COMPLETE** | Task edit/subject selector, Recharts visualizations, Account Export/Deletion UI, PostgreSQL persistence. |
| Billing & Quotas | Partial | Yes (Sandbox) | Live RLS | **PARTIALLY COMPLETE** | Invoices table & Portal button in UI; owner merchant/pricing approval for live billing. |
| Admin Console & Audit | Partial | Yes | Live RLS | **PARTIALLY COMPLETE** | Suspend confirmation + reason modal, Audit Log viewer UI, public repository methods. |

---

## 12. Testing Results

### Automated Checks Executed & Observed
- **API (`apps/api`):**
  - `uv run ruff check .` → **PASS** (0 errors)
  - `uv run mypy app` → **PASS** (0 issues across 40 source files)
  - `uv run pytest -v` → **PASS** (**16/16 passed** across unit, security, and integration tests)
- **Web (`apps/web`):**
  - `npm run lint` → **PASS** (0 errors, 0 warnings)
  - `npm run typecheck` → **PASS** (0 TypeScript errors)
  - `npm run test` → **PASS** (**9/9 Vitest tests passed**)
  - `npm run build` → **PASS** (28 static + 5 dynamic routes built)
  - `npm audit` → **FAIL / ADVISORY** (7 vulnerabilities: 2 critical, 3 high, 2 moderate)
- **Live Integrations Verified:**
  - Supabase PostgreSQL 17.12 (`apply_migrations.py` + `check_db.py`) → **PASS** (6/6 migrations applied, `pgvector 0.8.2`, 54/54 public tables `rls=True`).
  - Live Gemini (`smoke_gemini.py` with `gemini-3-flash-preview`, `MEDIUM` thinking) → **PASS** (grounded response + verified citation `['S1']` in 2909 ms).
  - Live Browser Preview (`http://localhost:3000/` via browser subagent) → **PASS** (`/`, `/pricing`, `/login` HTTP 200, zero console errors).
- **NOT VERIFIED (Cannot Confirm Without Additional Setup/Data):**
  - Live Supabase Auth sign-up / email confirmation / password reset redemption in browser.
  - Live PostgreSQL RLS negative tests (Tenant A vs Tenant B directly against Supabase Postgres).
  - Live Redis + Celery worker execution (Docker and `redis-server` not installed locally).
  - Visual comparison against the 29 Light & 29 Dark approved PNGs (`design/reference/{light,dark}` missing).
  - Staging / production deployment and backup/restore drill.

---

## 13. Prioritized Bug List

- **P0-1:** FastAPI runtime uses in-memory stores instead of live Supabase PostgreSQL (`apps/api/app/main.py:78-90`) → all data lost on restart.
- **P0-2:** Embeddings use SHA-256 `DeterministicEmbeddingProvider` (`apps/api/app/main.py:82`) → non-semantic vector search.
- **P0-3:** Document ingestion runs synchronously inside HTTP handler (`apps/api/app/api/v1/documents.py:278`) instead of Celery worker + `job_outbox`.
- **P0-4:** 7 npm vulnerabilities (2 critical, 3 high, 2 moderate) in `apps/web/package-lock.json`.
- **P1-1:** Missing `apps/web/middleware.ts` server-side auth route protection for `/app/*` and `/admin/*`.
- **P1-2:** `/reset-password` lacks recovery token redemption (set new password) flow, and `/auth/callback` route is missing.
- **P1-3:** Study tool generators (`study_tools.py`) use deterministic chunk slicing instead of `ProviderRouter` (Gemini) with structured JSON validation.
- **P1-4:** `onboarding/page.tsx` and `settings/page.tsx` have stale `useState` initialization before async `me` loads.
- **P1-5:** Missing UI wiring for existing backend features: Note Edit, Subject Rename, Document Rename/Move/Retry/Workspace link, Manual Flashcards CRUD, Account Export/Deletion, Billing Invoices/Portal, Admin Audit viewer.
- **P1-6:** Hardcoded fallback signing secrets in `storage.py` and `main.py` need strict startup rejection in staging/production.
- **P2-1:** `upload/page.tsx` ignores `?subjectId=` query param; `register/page.tsx` ignores `?plan=&interval=`.
- **P2-2:** Invalid Tailwind v3 classes `backdrop-blur-xs` (`dialog.tsx:51`) and `shadow-xs` (`(public)/page.tsx:152`).
- **P2-3:** Silent `.catch(() => {})` error swallowing across 6 frontend pages.
- **P2-4:** Admin Users Suspend/Reactivate lacks confirmation dialog and explicit reason input (`admin/users/page.tsx:55-64`).
- **P2-5:** `/app/chat` lacks SSE streaming, stop/cancel button, and mobile tab switching.
- **P2-6:** `admin.py` directly accesses private `_profiles`/`_documents`/`_jobs` repository attributes.
- **P3-1:** 4 generic `Sparkles` icons (`auth-shell.tsx`, `notes/page.tsx`, `flashcards/page.tsx`, `quizzes/new/page.tsx`) and 2 raw `<select>` elements (`notes/page.tsx`, `flashcards/page.tsx`).
- **P3-2:** Missing `updated_at` triggers on migrations `0004`–`0006` and missing `storage.objects` bucket RLS migration.

---

## 14. Recommended Implementation Roadmap

- **Phase A — Critical Bugs & Security (P0 + Security P1):**
  1. Implement `PostgresRepository` (using `psycopg_pool`) wired to the 54 live Supabase tables + Supabase Storage adapter.
  2. Add real Gemini/OpenAI embedding adapter + matching `pgvector` profile table migration (`e002` if 768-dim Gemini) and live Postgres RLS integration tests.
  3. Dispatch ingestion via Celery + `job_outbox` (with synchronous fallback only in unit tests).
  4. Resolve `npm audit` critical/high advisories, add `apps/web/middleware.ts`, add CSP header, and reject fallback dev secrets in staging/prod.
- **Phase B — Broken & Incomplete Functionality (P1):**
  1. Complete `/reset-password` recovery token flow and `/auth/callback`.
  2. Fix `useEffect` state hydration in `onboarding/page.tsx` and `settings/page.tsx`, plus `?subjectId=` on `upload/page.tsx` and `?plan=` on `register/page.tsx`.
  3. Wire Gemini `ProviderRouter` structured JSON generation into Notes summaries, Flashcards, and Quizzes.
  4. Wire missing UI actions: Note Edit, Subject Edit, Document Rename/Move/Retry/Workspace link, Manual Flashcard Deck/Card CRUD, Account Export/Deletion, Billing Invoices/Portal, Admin Audit table & Suspend confirmation modal.
- **Phase C — Frontend & UI/UX Improvements (P2):**
  1. Fix `backdrop-blur-xs` → `backdrop-blur-sm` and `shadow-xs` → `shadow-sm`.
  2. Replace all silent `.catch(() => {})` calls with `<Alert variant="error">` + retry buttons and `<Skeleton>` loaders.
  3. Add mobile tabs (`Chat | Sources | Citations`) and SSE streaming + cancel on `/app/chat`; add PDF.js preview on `/app/documents/[id]`; add Recharts to `/app/progress`.
- **Phase D — Backend & Database Improvements:**
  1. Refactor `admin.py` to use public repository methods.
  2. Move `RateLimiter` to Redis for multi-replica safety.
  3. Add `storage.objects` RLS migration and missing `updated_at` triggers on migrations `0004`–`0006`.
- **Phase E — AI-Looking Design & Icon Cleanup (P3):**
  1. Replace `Sparkles` icons in `auth-shell.tsx`, `notes/page.tsx`, `flashcards/page.tsx`, and `quizzes/new/page.tsx` with domain-specific icons (`Quote`, `FileText`, `Layers`, `ClipboardCheck`).
  2. Replace raw `<select>` elements in `notes/page.tsx` and `flashcards/page.tsx` with `<Select>`.
- **Phase F — Performance, Accessibility & Final Polish:**
  1. Compare all 29 routes against `design/reference/{light,dark}` PNGs once provided.
  2. Add keyboard shortcuts to Flashcard Review, submit confirmation to Quiz Attempt, and run full Playwright E2E + accessibility checks.

---

## 15. Final Project Health Assessment

*(Qualitative engineering audit estimates on a 0–100 scale, not certified measurements.)*

| Category | Score | Honest Rationale |
|---|---:|---|
| **Frontend Quality** | 72 / 100 | Clean TypeScript strict build and shared primitives, but missing server auth middleware, several unwired backend actions, silent `.catch()` blocks, and 2 invalid Tailwind v3 classes. |
| **Backend Quality** | 68 / 100 | Clean FastAPI/Pydantic architecture, live Gemini 3 Flash integration, and strong error/auth contracts, but held back heavily by in-memory runtime stores, mock embeddings, and synchronous ingestion. |
| **UI/UX Quality** | 70 / 100 | Cohesive Indigo & Violet light/dark theme and accessible primitives, but needs mobile chat tabs, PDF.js viewer, Recharts progress charts, and PNG visual diff verification. |
| **Feature Completeness** | 64 / 100 | All 29 route surfaces exist, but key CRUD/edit/export/audit/reset-redemption workflows are incomplete between frontend and backend. |
| **Database Quality** | 88 / 100 | Strong normalized multi-tenant schema (54 live tables, `pgvector 0.8.2`, 100% RLS enabled, composite FKs); needs `storage.objects` RLS migration and runtime wiring. |
| **Security** | 74 / 100 | Strong JWT, RLS, prompt-injection, quiz-key isolation, and HMAC webhook controls; deducts for 7 npm advisories, missing `middleware.ts`, missing CSP, and dev fallback secrets. |
| **Performance** | 65 / 100 | Fast Next.js static builds and lightweight bundles, but synchronous ingestion and in-memory single-node rate limiting/stores will not scale under load. |
| **Overall Maintainability** | 82 / 100 | Clean monorepo boundaries, ADRs, pinned lockfiles, strict `mypy`/`tsc`, CI workflow, and clear separation of concerns. |
