from datetime import datetime

from sqlalchemy import REAL, ForeignKey, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_column


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"))
    villain_id: Mapped[int | None] = mapped_column(ForeignKey("villains.id"))
    content: Mapped[str] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(Text)
    reliability: Mapped[float] = mapped_column(REAL, default=0.5)
    clearance: Mapped[int] = mapped_column(SmallInteger, default=1)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = created_column()
