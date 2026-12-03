from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.enums import ReviewStatus


class IncidentVillain(Base):
    __tablename__ = "incident_villains"
    __table_args__ = (UniqueConstraint("incident_id", "villain_id", name="uq_incident_villain"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    villain_id: Mapped[int] = mapped_column(ForeignKey("villains.id"))
    evidence_revision: Mapped[int]
    status: Mapped[str] = mapped_column(String(12), server_default=ReviewStatus.SUGGESTED.value)
    source: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str] = mapped_column(Text)
    evidence_incident_ids: Mapped[list[int]] = mapped_column(JSON)
    evidence_report_ids: Mapped[list[int]] = mapped_column(JSON)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_reason: Mapped[str | None] = mapped_column(Text)
