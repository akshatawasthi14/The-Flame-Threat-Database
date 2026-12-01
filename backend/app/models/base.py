from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    pass


def created_column():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def updated_column():
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
