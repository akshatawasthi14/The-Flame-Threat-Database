from datetime import datetime

from sqlalchemy import REAL, DateTime, SmallInteger, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_column, updated_column


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, default="")
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None]
    lng: Mapped[float | None]
    category: Mapped[str] = mapped_column(Text, default="other")
    ability_category: Mapped[str] = mapped_column(Text, default="unknown")
    ability_tags: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    impact_level: Mapped[int | None] = mapped_column(SmallInteger)
    energy_intensity: Mapped[float | None] = mapped_column(REAL)
    threat_level: Mapped[str | None] = mapped_column(Text)
    threat_reason: Mapped[str | None] = mapped_column(Text)
    clearance: Mapped[int] = mapped_column(SmallInteger, default=1)
    created_at: Mapped[datetime] = created_column()
    updated_at: Mapped[datetime] = updated_column()
