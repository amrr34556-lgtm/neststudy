# Supabase Database Migrations

All database schema, RLS policies, indexes, and SQL functions live in this folder as strictly ordered SQL files:

```text
YYYYMMDDHHMMSS_<short_snake_case_description>.sql
```

## Rules
1. Every migration must be reviewed and tested in development/staging before applying to production.
2. Never perform manual production-only schema edits.
3. Every migration must include a brief header comment stating its purpose and rollback / forward-fix strategy.
4. Tenant-owned tables must enable Row-Level Security (RLS) in the same migration that creates them.
5. Do not hard-code secrets or production user UUIDs in migrations.
