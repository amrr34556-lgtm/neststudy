# ADR-004: Asynchronous Worker Topology and Durable Job Outbox

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
Document parsing, chunking, embedding, AI study tool generation, exports, and deletion purges are long-running and must survive worker restarts without duplicate billing or partial indexing.

## Decision
1. **PostgreSQL as Authority, Redis as Ephemeral Broker:** Durable job state, progress, leases, and idempotency keys live in PostgreSQL (`ingestion_jobs`, `job_outbox`). Redis serves only as Celery broker, result backend, and short-lived rate-limit/cache store.
2. **Reference-Only Payloads:** Celery tasks receive only IDs (`job_id`, `workspace_id`, `resource_id`) and reload authoritative state from PostgreSQL, verifying tenant ownership before executing.
3. **Separate Queues:** Ingestion, AI generation, and housekeeping tasks can be routed to separate Celery queues so large PDFs do not starve interactive study tool generation.
4. **Idempotent Retries:** Transient failures retry with capped exponential backoff + jitter; permanent validation errors fail cleanly with sanitized error codes.

## Consequences
- Worker crashes or broker restarts cannot silently drop or double-publish document revisions.
