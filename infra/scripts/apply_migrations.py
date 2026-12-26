"""Safe transactional SQL migration runner for StudyNest Supabase PostgreSQL."""

from __future__ import annotations

import hashlib
import pathlib
import sys

import psycopg

from app.core.config import get_settings

MIGRATIONS_DIR = pathlib.Path(__file__).resolve().parents[2] / "supabase" / "migrations"


def main() -> int:
    settings = get_settings()
    db_url = settings.database_migration_url or settings.database_url
    if not db_url:
        print("ERROR: DATABASE_MIGRATION_URL / DATABASE_URL is not configured.")
        return 2

    sql_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not sql_files:
        print("No SQL migration files found.")
        return 0

    try:
        with psycopg.connect(db_url, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    create table if not exists public.schema_migrations (
                        version text primary key,
                        checksum text not null,
                        applied_at timestamptz not null default now()
                    )
                    """
                )
            conn.commit()

            with conn.cursor() as cur:
                cur.execute("select pg_advisory_xact_lock(173194, 2)")
                cur.execute("select version, checksum from public.schema_migrations")
                applied = {row[0]: row[1] for row in cur.fetchall()}

            for path in sql_files:
                version = path.name
                sql_text = path.read_text(encoding="utf-8")
                checksum = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()

                if version in applied:
                    if applied[version] != checksum:
                        conn.rollback()
                        print(f"ERROR: Checksum mismatch for already-applied migration {version}")
                        return 3
                    print(f"SKIP  {version} (already applied)")
                    continue

                print(f"APPLY {version} ...")
                with conn.cursor() as cur:
                    cur.execute(sql_text)
                    cur.execute(
                        "insert into public.schema_migrations (version, checksum) values (%s, %s)",
                        (version, checksum),
                    )
                print(f"STAGED  {version}")
            conn.commit()

        print("All migrations verified/applied successfully.")
        return 0
    except Exception as exc:
        print(f"Migration failed: {type(exc).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
