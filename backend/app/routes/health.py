from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import token_settings
from app.database import get_engine
from app.ml.classifier import model_path
from scripts.init_db import MIGRATIONS

router = APIRouter(tags=["Health"])


@router.get("/healthz")
def live():
    return {"status": "ok"}


@router.get("/readyz")
def ready():
    try:
        token_settings()
        latest = max(path.name for path in MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql"))
        with get_engine().connect() as connection:
            current = connection.scalar(text("SELECT 1 FROM schema_migrations WHERE name=:name"), {"name": latest})
        if current != 1 or not model_path().is_file():
            raise RuntimeError
    except (SQLAlchemyError, OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(503, "Service is not ready.") from exc
    return {"status": "ready"}
