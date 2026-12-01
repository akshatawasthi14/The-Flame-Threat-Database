from datetime import datetime

from sqlalchemy import REAL, DateTime, ForeignKey, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_column


class ThreatAssessment(Base):
    __tablename__ = "threat_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    suggested_level: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(REAL)
    reason: Mapped[str] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(Text)
    review_required: Mapped[bool] = mapped_column(default=True)
    review_status: Mapped[str] = mapped_column(Text, default="suggested")
    clearance: Mapped[int] = mapped_column(SmallInteger, default=1)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_column()
