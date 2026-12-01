"""Engine and sessions."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

# pre_ping/recycle replace connections that a free-tier host closed while idle
engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_recycle=1800)


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """One session per request. Anything not committed is rolled back."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
