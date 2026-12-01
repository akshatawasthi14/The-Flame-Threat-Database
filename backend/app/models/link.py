from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, SmallInteger, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_column


class IncidentVillain(Base):
    __tablename__ = "incident_villains"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    villain_id: Mapped[int] = mapped_column(ForeignKey("villains.id"))
    status: Mapped[str] = mapped_column(Text, default="suggested")
    source: Mapped[str] = mapped_column(Text)
    evidence_report_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    clearance: Mapped[int] = mapped_column(SmallInteger, default=1)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_column()
