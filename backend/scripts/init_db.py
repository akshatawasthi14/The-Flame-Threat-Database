"""Apply numbered PostgreSQL migrations with a transaction per run."""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

from app.config import ENV_FILE, postgres_url
from app.database import get_engine

MIGRATIONS = Path(__file__).with_name("sql")

def migrate(engine):
    names = [path.name for path in sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql"))]
    if not names or len({name[:3] for name in names}) != len(names):
        raise RuntimeError("Expected numbered migrations with unique version prefixes.")
    applied = []
    with engine.begin() as connection:
        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(24011701)")
        connection.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY)"
        )
        existing = set(connection.exec_driver_sql("SELECT name FROM schema_migrations").scalars())
        if existing != set(names[:len(existing)]):
            raise RuntimeError("The database migration history does not match this checkout.")
        for name in names[len(existing):]:
            sql = (MIGRATIONS / name).read_text(encoding="utf-8")
            connection.exec_driver_sql(sql)
            connection.exec_driver_sql("INSERT INTO schema_migrations(name) VALUES (%s)", (name,))
            applied.append(name)
    return applied

if __name__ == "__main__":
    load_dotenv(ENV_FILE)
    dsn = os.getenv("MIGRATION_DATABASE_URL", "").strip()
    engine = create_engine(postgres_url(dsn), hide_parameters=True) if dsn else get_engine()
    try:
        applied = migrate(engine)
    finally:
        engine.dispose()
    print("Applied " + ", ".join(applied) if applied else "Database is up to date.")
