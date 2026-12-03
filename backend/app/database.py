from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.config import database_url

class Base(DeclarativeBase):
    pass

@lru_cache
def get_engine():
    return create_engine(database_url(), pool_pre_ping=True, pool_size=5, max_overflow=5,
                         pool_timeout=8, connect_args={"connect_timeout": 5}, hide_parameters=True)

def get_session():
    with Session(get_engine()) as session:
        yield session
