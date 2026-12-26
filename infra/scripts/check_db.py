"""Read-only database connectivity and pgvector availability check."""

from __future__ import annotations

import sys

import psycopg

from app.core.config import get_settings


def main() -> int:
    settings = get_settings()
    if not settings.database_url:
        print("DATABASE_URL is not configured.")
        return 2

    try:
        with psycopg.connect(settings.database_url, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version()")
                row = cur.fetchone()
                print("PostgreSQL:", row[0] if row else "unknown")

                cur.execute(
                    "SELECT name, default_version, installed_version "
                    "FROM pg_available_extensions WHERE name = 'vector'"
                )
                ext = cur.fetchone()
                print("pgvector:", ext)

                cur.execute(
                    "SELECT tablename, rowsecurity FROM pg_tables "
                    "WHERE schemaname = 'public' ORDER BY tablename"
                )
                tables = cur.fetchall()
                print(f"Public tables ({len(tables)}):")
                for name, rls in tables:
                    print(f"  - {name}: rls={rls}")
        return 0
    except Exception as exc:
        print(f"Database check failed: {type(exc).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
