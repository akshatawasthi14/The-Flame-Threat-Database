"""Every setting and threshold in one place. Plain dataclass: values come from the environment
(or backend/.env), and unit tests can build Settings(...) without a database or a secret."""
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")   # real env variables win
except ImportError:  # pragma: no cover
    pass


class ConfigError(RuntimeError):
    pass


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _driver_url(url: str) -> str:
    """Hosts hand out postgres:// URLs; SQLAlchemy needs the psycopg 3 driver spelled out."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _from_env(name: str, default: str = ""):
    return field(default_factory=lambda: _env(name, default))


@dataclass
class Settings:
    app_env: str = _from_env("APP_ENV", "development")
    database_url: str = _from_env("DATABASE_URL", "postgresql+psycopg://flame:flame@localhost:5432/flame")
    jwt_secret: str = _from_env("JWT_SECRET")
    jwt_expire_minutes: int = field(default_factory=lambda: int(_env("JWT_EXPIRE_MINUTES", "60")))
    frontend_origin: str = _from_env("FRONTEND_ORIGIN", "http://localhost:5173")

    groq_api_key: str = _from_env("GROQ_API_KEY")
    llm_model: str = _from_env("LLM_MODEL")
    llm_timeout_seconds: float = 30.0

    embedding_backend: str = _from_env("EMBEDDING_BACKEND", "model")   # model | hash (tests only)
    embedding_model: str = _from_env("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    embedding_dim: int = 384                       # must match vector(384) in schema.sql
    chunk_words: int = 140                         # about 200 tokens; model limit is 256
    chunk_overlap_words: int = 20

    candidates_per_path: int = 20
    rrf_k: int = 60
    top_k: int = 8
    min_similarity: float = 0.25
    similarity_threshold: float = 0.55             # fallback until calibrate_similarity.py runs
    review_confidence_threshold: float = 0.70
    heatmap_cell_degrees: float = 0.005

    login_limit_per_ip: int = 5
    login_limit_per_email: int = 10
    login_window_seconds: int = 60

    alert_timezone: str = _from_env("ALERT_TIMEZONE", "America/New_York")
    location_radius_km: float = 2.0
    location_window_days: int = 7
    location_min_incidents: int = 3
    ability_window_days: int = 14
    ability_min_incidents: int = 3
    timing_span_hours: int = 2
    timing_window_days: int = 14
    timing_min_incidents: int = 3
    spike_baseline_days: int = 30
    spike_sigma: float = 2.0
    spike_min_incidents: int = 3

    def __post_init__(self) -> None:
        self.database_url = _driver_url(self.database_url)

    def validate(self) -> None:
        """Called at start-up: refuse to run with unsafe settings."""
        if len(self.jwt_secret) < 32 or "change_me" in self.jwt_secret.lower():
            raise ConfigError("JWT_SECRET must be a random string of at least 32 characters")
        if self.frontend_origin in ("", "*"):
            raise ConfigError("FRONTEND_ORIGIN must be one exact origin, not '*'")
        if self.embedding_backend not in ("model", "hash"):
            raise ConfigError("EMBEDDING_BACKEND must be 'model' or 'hash'")
        if self.app_env == "production" and self.embedding_backend == "hash":
            raise ConfigError("The hash embedder has no meaning; it is not allowed in production")
        try:
            ZoneInfo(self.alert_timezone)
        except Exception as exc:
            raise ConfigError(f"Unknown ALERT_TIMEZONE: {self.alert_timezone}") from exc


@lru_cache
def get_settings() -> Settings:
    return Settings()
