from sqlalchemy import JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Villain(Base):
    __tablename__ = "villains"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    aliases: Mapped[list[str]] = mapped_column(JSON)
    abilities: Mapped[list[str]] = mapped_column(JSON)
    affiliations: Mapped[list[str]] = mapped_column(JSON)
    characteristics: Mapped[str] = mapped_column(Text)
    last_location: Mapped[str | None] = mapped_column(String(250))
    status: Mapped[str] = mapped_column(String(24))
