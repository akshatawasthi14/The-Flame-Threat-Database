"""Create extensions, tables, constraints, triggers and indexes. Safe to re-run.

python scripts/init_db.py            # create what is missing
python scripts/init_db.py --reset    # DROP all tables first (destroys data)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings  # noqa: E402
from app.database import engine  # noqa: E402

SQL_DIR = Path(__file__).resolve().parent / "sql"
TABLES = ("audit_logs", "alerts", "threat_assessments", "document_chunks", "incident_villains",
          "reports", "incidents", "villains", "users")


def run_sql(statements: str) -> None:
    connection = engine.raw_connection()      # lets one call run a multi-statement script
    try:
        with connection.cursor() as cursor:
            cursor.execute(statements)
        connection.commit()                   # all or nothing
    finally:
        connection.close()


def init(reset: bool = False) -> None:
    if reset:
        run_sql("".join(f"DROP TABLE IF EXISTS {name} CASCADE;" for name in TABLES))
    for name in ("schema.sql", "indexes.sql"):
        run_sql((SQL_DIR / name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    if args.reset and get_settings().app_env == "production":
        sys.exit("Refusing to --reset while APP_ENV=production")
    init(args.reset)
    print("Database ready.")
