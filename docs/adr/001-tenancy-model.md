# ADR-001: Multi-Tenancy and Workspace Ownership Model

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
StudyNest is a multi-tenant SaaS where each student owns private documents, embeddings, chat threads, notes, flashcards, quizzes, study plans, and subscriptions.

## Decision
1. **Single Personal Workspace in v1:** Each signed-up user is idempotently provisioned exactly one personal `workspace` (`workspaces.owner_user_id` unique in v1) with an `owner` row in `workspace_members`.
2. **Tenant Scoping:** Every tenant-owned business table carries a non-null `workspace_id uuid` and a composite `UNIQUE (workspace_id, id)` constraint. Child references use composite foreign keys `(workspace_id, parent_id)` where feasible to prevent cross-tenant linking at the database level.
3. **Defense in Depth:** Supabase PostgreSQL Row-Level Security (RLS) is enabled on all tenant tables and private storage buckets. FastAPI verifies Supabase JWTs on every protected request, resolves the caller's identity from verified claims (`sub`), and never trusts client-supplied `user_id`, `workspace_id` ownership, or `role`.
4. **No Collaboration in v1:** Invitations, shared workspaces, and multi-member roles remain disabled until explicitly designed and tested in a future release.

## Consequences
- Quotas and subscriptions bind cleanly to `workspace_id`, preventing quota multiplication across multiple workspaces.
- Future collaborative workspaces can expand `workspace_members` without changing the `workspace_id` foreign-key topology.
