from datetime import datetime

from sqlalchemy import Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_column, updated_column


class Villain(Base):
    __tablename__ = "villains"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    abilities: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    affiliations: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    last_location: Mapped[str | None] = mapped_column(Text)
    last_lat: Mapped[float | None]
    last_lng: Mapped[float | None]
    status: Mapped[str] = mapped_column(Text, default="unknown")
    threat_level: Mapped[str | None] = mapped_column(Text)
    threat_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_column()
    updated_at: Mapped[datetime] = updated_column()
