from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.enums import IncidentStatus, LinkingStatus


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True)
    summary: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(250))
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(24), server_default=IncidentStatus.AWAITING_ANALYSIS.value)
    evidence_revision: Mapped[int] = mapped_column(server_default="1")
    reviewed_revision: Mapped[int | None]
    evidence_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    threat_level: Mapped[str | None] = mapped_column(String(12))
    linking_status: Mapped[str] = mapped_column(String(12), server_default=LinkingStatus.PENDING.value)
    link_reviewed_revision: Mapped[int | None]
    link_review_reason: Mapped[str | None] = mapped_column(Text)
    link_reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    link_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reassessment_requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reassessment_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reassessment_reason: Mapped[str | None] = mapped_column(Text)
    borough: Mapped[str | None] = mapped_column(String(20))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)

    @property
    def classification_current(self) -> bool:
        return self.threat_level is not None and self.reviewed_revision == self.evidence_revision

    @property
    def current_linking_status(self) -> str:
        return self.linking_status if self.link_reviewed_revision == self.evidence_revision else LinkingStatus.PENDING.value

    @property
    def analyst_reviewed(self) -> bool:
        return self.classification_current and self.current_linking_status != LinkingStatus.PENDING.value

    @property
    def needs_reassessment(self) -> bool:
        return self.status == IncidentStatus.NEEDS_REASSESSMENT.value
