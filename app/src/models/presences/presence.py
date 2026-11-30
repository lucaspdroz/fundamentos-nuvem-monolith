from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.core.clock import now
from src.database.connection import Base

PRESENCE_PENDING = "pending"
PRESENCE_APPROVED = "approved"
PRESENCE_REJECTED = "rejected"


class Presence(Base):
    """Registro de presenca (tabela "registry" do diagrama): sala, disciplina, horario e aprovacao."""

    __tablename__ = "user_presences"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "subject_id",
            "presence_date",
            name="uq_user_subject_presence_day",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"),
        index=True,
    )
    presence: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    presence_date: Mapped[date] = mapped_column(Date, index=True)
    room: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20), default=PRESENCE_PENDING, index=True)
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
