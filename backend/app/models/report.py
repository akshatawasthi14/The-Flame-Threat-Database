from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.enums import ReportStatus

class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (Index("ix_reports_reporter_id_id", "reporter_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"))
    account: Mapped[str] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(250))
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(20), server_default=ReportStatus.SUBMITTED.value)
