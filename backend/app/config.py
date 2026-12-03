import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from sqlalchemy import URL, make_url

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def groq_settings() -> tuple[str, str]:
    load_dotenv(ENV_FILE)
    model = os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-20b"
    return model, os.getenv("GROQ_API_KEY", "").strip()


def gemini_settings() -> tuple[str, str]:
    load_dotenv(ENV_FILE)
    model = os.getenv("GEMINI_EMBEDDING_MODEL", "").strip() or "gemini-embedding-2"
    return model, os.getenv("GEMINI_API_KEY", "").strip()


def postgres_url(dsn: str) -> URL:
    url = make_url(dsn)
    if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
        raise RuntimeError("Database URLs must point to PostgreSQL.")
    if os.getenv("APP_ENV", "development").lower() == "production":
        if url.host not in {None, "localhost", "127.0.0.1", "::1"}:
            mode = url.query.get("sslmode")
            if mode not in {"require", "verify-ca", "verify-full"}:
                raise RuntimeError("Hosted PostgreSQL requires sslmode=require or stricter.")
    return url.set(drivername="postgresql+psycopg")


@lru_cache
def database_url() -> URL:
    load_dotenv(ENV_FILE)
    dsn = os.getenv("DATABASE_URL", "").strip()
    if dsn:
        return postgres_url(dsn)
    if os.getenv("APP_ENV", "development").lower() == "production":
        raise RuntimeError("Set DATABASE_URL for production.")
    password = os.environ.get("PGPASSWORD")
    if not password:
        raise RuntimeError("Set PGPASSWORD in backend/.env or the environment.")
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("PGUSER", "flame_app"),
        password=password,
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "flame_threat"),
    )

@lru_cache
def token_settings() -> tuple[str, int]:
    load_dotenv(ENV_FILE)
    secret = os.getenv("JWT_SECRET", "")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("Set a random JWT_SECRET of at least 32 bytes in backend/.env.")
    ttl = int(os.getenv("JWT_TTL_MINUTES", "60"))
    if not 1 <= ttl <= 1440:
        raise RuntimeError("JWT_TTL_MINUTES must be between 1 and 1440.")
    return secret, ttl


def http_settings() -> tuple[bool, list[str]]:
    load_dotenv(ENV_FILE)
    production = os.getenv("APP_ENV", "development").lower() == "production"
    origins = []
    for value in os.getenv("FRONTEND_ORIGINS", "").split(","):
        origin = value.strip().rstrip("/")
        if not origin:
            continue
        parsed = urlsplit(origin)
        schemes = {"https"} if production else {"http", "https"}
        if (parsed.scheme not in schemes or not parsed.hostname or "*" in origin
                or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment):
            raise RuntimeError("FRONTEND_ORIGINS must contain exact browser origins.")
        origins.append(origin)
    return production, origins
