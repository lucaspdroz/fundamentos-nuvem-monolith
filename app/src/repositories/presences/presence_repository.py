from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.transaction import commit_or_raise_duplicate
from src.models.presences.presence import PRESENCE_APPROVED, PRESENCE_PENDING, Presence
from src.models.subjects.subject import Subject


class PresenceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_by_user(self, user_id: int) -> list[tuple[Presence, str]]:
        """Presencas do usuario (mais recente primeiro) com o nome da disciplina."""
        stmt = (
            select(Presence, Subject.name)
            .join(Subject, Subject.id == Presence.subject_id)
            .where(Presence.user_id == user_id)
            .order_by(Presence.presence.desc())
        )
        return [(presence, name) for presence, name in self.db.execute(stmt)]

    def list_for_subject_on(self, subject_id: int, day: date) -> list[Presence]:
        stmt = select(Presence).where(
            Presence.subject_id == subject_id,
            Presence.presence_date == day,
        )
        return list(self.db.scalars(stmt))

    def get_for_subject(self, presence_id: int, subject_id: int) -> Presence | None:
        stmt = select(Presence).where(
            Presence.id == presence_id,
            Presence.subject_id == subject_id,
        )
        return self.db.scalar(stmt)

    def get_for_user(self, presence_id: int, user_id: int) -> Presence | None:
        stmt = select(Presence).where(
            Presence.id == presence_id,
            Presence.user_id == user_id,
        )
        return self.db.scalar(stmt)

    def exists_on(self, user_id: int, subject_id: int, day: date) -> bool:
        stmt = select(Presence.id).where(
            Presence.user_id == user_id,
            Presence.subject_id == subject_id,
            Presence.presence_date == day,
        )
        return self.db.scalar(stmt) is not None

    def approved_exists_on(self, user_id: int, day: date) -> bool:
        stmt = select(Presence.id).where(
            Presence.user_id == user_id,
            Presence.presence_date == day,
            Presence.status == PRESENCE_APPROVED,
        )
        return self.db.scalar(stmt.limit(1)) is not None

    def add(self, presence: Presence) -> Presence:
        self.db.add(presence)
        commit_or_raise_duplicate(self.db)
        self.db.refresh(presence)
        return presence

    def save(self, presence: Presence) -> Presence:
        self.db.commit()
        self.db.refresh(presence)
        return presence

    def delete(self, presence: Presence) -> None:
        self.db.delete(presence)
        self.db.commit()

    def class_days(self, subject_id: int, start: date, end: date) -> set[date]:
        """Dias em que houve aula da disciplina: dias com pelo menos uma presenca aprovada nela. Intervalo [start, end)."""
        stmt = (
            select(Presence.presence_date)
            .distinct()
            .where(
                Presence.subject_id == subject_id,
                Presence.status == PRESENCE_APPROVED,
                Presence.presence_date >= start,
                Presence.presence_date < end,
            )
        )
        return set(self.db.scalars(stmt))

    def class_days_by_subject(self, end: date) -> dict[int, set[date]]:
        """Dias de aula de todas as disciplinas (com presenca aprovada), antes de end."""
        stmt = (
            select(Presence.subject_id, Presence.presence_date)
            .distinct()
            .where(
                Presence.status == PRESENCE_APPROVED,
                Presence.presence_date < end,
            )
        )
        result: dict[int, set[date]] = {}
        for subject_id, day in self.db.execute(stmt):
            result.setdefault(subject_id, set()).add(day)
        return result

    def covered_days_by_user(self, user_ids: list[int], end: date) -> dict[tuple[int, int], set[date]]:
        """Dias que nao contam como falta (presenca aprovada ou pendente), por (usuario, disciplina), antes de end."""
        stmt = select(Presence.user_id, Presence.subject_id, Presence.presence_date).where(
            Presence.user_id.in_(user_ids),
            Presence.status.in_([PRESENCE_APPROVED, PRESENCE_PENDING]),
            Presence.presence_date < end,
        )
        result: dict[tuple[int, int], set[date]] = {}
        for user_id, subject_id, day in self.db.execute(stmt):
            result.setdefault((user_id, subject_id), set()).add(day)
        return result

    def users_approved_on(self, day: date) -> set[int]:
        stmt = (
            select(Presence.user_id)
            .distinct()
            .where(
                Presence.presence_date == day,
                Presence.status == PRESENCE_APPROVED,
            )
        )
        return set(self.db.scalars(stmt))

    def days_with_status(
        self,
        user_id: int,
        subject_id: int,
        start: date,
        end: date,
        status: str,
    ) -> set[date]:
        """Dias em que o usuario tem registro com o status informado na disciplina. Intervalo [start, end)."""
        stmt = select(Presence.presence_date).where(
            Presence.user_id == user_id,
            Presence.subject_id == subject_id,
            Presence.presence_date >= start,
            Presence.presence_date < end,
            Presence.status == status,
        )
        return set(self.db.scalars(stmt))

    def attended_days(self, user_id: int, subject_id: int, start: date, end: date) -> set[date]:
        """Dias com presenca aprovada na disciplina. Intervalo [start, end)."""
        return self.days_with_status(user_id, subject_id, start, end, PRESENCE_APPROVED)

    def pending_days(self, user_id: int, subject_id: int, start: date, end: date) -> set[date]:
        """Dias com presenca aguardando aprovacao na disciplina. Intervalo [start, end)."""
        return self.days_with_status(user_id, subject_id, start, end, PRESENCE_PENDING)
