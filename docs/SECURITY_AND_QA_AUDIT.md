# StudyNest — Phase 10 Security, Privacy & QA Audit Report

**Audit Date:** 2026-12-26  
**Scope:** Phases 0–9 across `apps/api`, `apps/web`, `supabase/migrations`, and `infra/`.  
**Recommendation:** **NO-GO for public production launch** until external credentials, visual PNG diff, live staging deploy, and commercial/legal sign-off below are completed. **PASS** for deterministic engineering & security gates.

## 1. Security Controls Verified
| Control Area | Implementation & Evidence | Status |
|---|---|---|
| JWT & Auth | Server-verified signature (JWKS / HS256 test), issuer, audience, expiry (`apps/api/app/auth/jwt.py`); suspended accounts blocked (403); `extra="forbid"` blocks status/role injection. | PASS |
| Database RLS & Tenancy | 54 public tables applied live to Supabase PostgreSQL 17.12; **54/54 verified `rls=True`** via `infra/scripts/check_db.py`; composite tenant FKs `(workspace_id, id)` prevent cross-tenant linking. | PASS |
| Upload & File Hardening | Server-side magic-byte validation (`parsers.py`), zip-bomb uncompressed limit, encrypted PDF & image-only PDF rejection, short-lived HMAC-signed private URLs, immediate chunk/embedding revocation on delete. | PASS |
| RAG & Prompt Injection | Strict workspace + ready-revision scoping in `retrieval.py`; untrusted directives sanitized; citation allowlist drops fabricated `[S#]`; explicit insufficient-evidence abstention; deleted source citations redacted. | PASS |
| Quiz Integrity | `quiz_options` & `quiz_questions` direct client SELECT revoked in SQL; attempt API strips `is_correct` & `explanation` before submit; deterministic server-side grading. | PASS |
| Billing & Quotas | Raw-body HMAC-SHA256 webhook signature verification; replay deduplication; out-of-order stale event rejection; thread-safe atomic `reserve -> commit / release` quota enforcement (25/25 Free cap tested). | PASS |
| Admin RBAC & Audit | Server-enforced `require_platform_admin` (403 for students); append-only audit log; metadata-only document view never leaks student text; settings endpoint rejects secret fields. | PASS |
| Security Headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` on both FastAPI and Next.js. | PASS |

## 2. Known Residual Risks & Pre-Launch Blockers (Owner Action Required)
1. **Visual Reference Verification (Medium):** `design/reference/light/` and `design/reference/dark/` PNGs were not supplied in the workspace; compare rendered pages against approved PNGs before launch.
2. **Persistence Wiring (High for Staging/Prod):** Live Supabase PostgreSQL schema & RLS are deployed, while FastAPI runtime services still default to in-memory stores for deterministic offline tests. Wire PostgreSQL repository adapters with connection pooling (`psycopg_pool`) before staging traffic.
3. **External Credentials (High for Staging/Prod):** Configure `OPENAI_API_KEY` / `GEMINI_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, and managed Redis URL in secret manager.
4. **Live Billing & Legal Sign-off (Critical for Public Launch):** Confirm eligible payment merchant, final commercial pricing, tax/refund terms, and legal privacy/terms policies before disabling sandbox billing mode.
5. **NPM Audit Advisories (Medium):** `npm install` reported transitive advisories in dev/Next.js dependency tree; review and patch before production container build.
