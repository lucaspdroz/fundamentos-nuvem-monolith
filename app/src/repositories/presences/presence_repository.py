from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.transaction import commit_or_raise_duplicate
from src.models.presences.presence import Presence
from src.models.users.user import User


class PresenceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_by_user(self, user_id: int) -> list[Presence]:
        stmt = (
            select(Presence)
            .where(Presence.user_id == user_id)
            .order_by(Presence.presence.desc())
        )
        return list(self.db.scalars(stmt))

    def get_for_user(self, presence_id: int, user_id: int) -> Presence | None:
        stmt = select(Presence).where(
            Presence.id == presence_id,
            Presence.user_id == user_id,
        )
        return self.db.scalar(stmt)

    def exists_on(self, user_id: int, day: date) -> bool:
        stmt = select(Presence.id).where(
            Presence.user_id == user_id, Presence.presence_date == day
        )
        return self.db.scalar(stmt) is not None

    def add(self, presence: Presence) -> Presence:
        self.db.add(presence)
        commit_or_raise_duplicate(self.db)
        self.db.refresh(presence)
        return presence

    def delete(self, presence: Presence) -> None:
        self.db.delete(presence)
        self.db.commit()

    def class_days(self, course: str, turn: str, start: date, end: date) -> set[date]:
        """Dias em que houve aula para o curso/turno: dias em que alguem da turma fez presenca.

        Intervalo [start, end).
        """
        stmt = (
            select(Presence.presence_date)
            .distinct()
            .join(User, User.id == Presence.user_id)
            .where(
                User.course == course,
                User.turn == turn,
                Presence.presence_date >= start,
                Presence.presence_date < end,
            )
        )
        return set(self.db.scalars(stmt))

    def attended_days(self, user_id: int, start: date, end: date) -> set[date]:
        """Dias em que o usuario fez presenca. Intervalo [start, end)."""
        stmt = select(Presence.presence_date).where(
            Presence.user_id == user_id,
            Presence.presence_date >= start,
            Presence.presence_date < end,
        )
        return set(self.db.scalars(stmt))
