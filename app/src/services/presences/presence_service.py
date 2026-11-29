import logging
from datetime import date

from src.core.clock import now, to_local_date, today
from src.core.exceptions import ConflictError, DuplicateRecordError, NotFoundError
from src.models.presences.presence import Presence
from src.models.users.user import User
from src.repositories.presences.presence_repository import PresenceRepository
from src.repositories.users.user_repository import UserRepository
from src.schemas.presences.presence import AttendanceSummary, PresenceCreate, PresenceRead

logger = logging.getLogger(__name__)


class PresenceService:
    def __init__(self, users: UserRepository, presences: PresenceRepository) -> None:
        self.users = users
        self.presences = presences

    def check_in(self, user_id: int, data: PresenceCreate) -> Presence:
        user = self._get_user(user_id)
        current = now()

        if self.presences.exists_on(user.id, current.date()):
            raise ConflictError("Presença de hoje já registrada")

        try:
            presence = self.presences.add(
                Presence(
                    user_id=user.id,
                    presence=current,
                    presence_date=current.date(),
                    room=data.room,
                    created_at=current,
                )
            )
        except DuplicateRecordError:
            raise ConflictError("Presença de hoje já registrada") from None
        logger.info(
            "Presença registrada",
            extra={
                "event": "presence.checked_in",
                "user_id": user.id,
                "registration": user.registration,
                "professor": user.professor,
                "course": user.course,
                "turn": user.turn,
                "room": presence.room,
            },
        )
        return presence

    def delete(self, user_id: int, presence_id: int) -> None:
        user = self._get_user(user_id)
        presence = self.presences.get_for_user(presence_id, user.id)
        if presence is None:
            raise NotFoundError("Presença não encontrada")
        presence_date = presence.presence_date
        self.presences.delete(presence)
        logger.info(
            "Presença excluída",
            extra={
                "event": "presence.deleted",
                "user_id": user.id,
                "registration": user.registration,
                "presence_date": presence_date,
            },
        )

    def summary(self, user_id: int) -> AttendanceSummary:
        user = self._get_user(user_id)
        absences = self.absence_dates(user)
        return AttendanceSummary(
            user_id=user.id,
            registration=user.registration,
            professor=user.professor,
            present_today=self.is_present_today(user),
            total_absences=len(absences),
            absences=absences,
            presences=[
                PresenceRead.model_validate(p) for p in self.presences.list_by_user(user.id)
            ],
        )

    def is_present_today(self, user: User) -> bool:
        return self.presences.exists_on(user.id, today())

    def count_absences(self, user: User) -> int:
        return len(self.absence_dates(user))

    def absence_dates(self, user: User) -> list[date]:
        """Faltas = dias de aula da turma (desde o cadastro, sem contar hoje) sem presenca do aluno.

        Como nao existe calendario de aulas, um "dia de aula" e qualquer dia em que
        alguem do mesmo curso e turno fez presenca. Professores nao tem faltas.
        """
        if user.professor:
            return []
        start = to_local_date(user.created_at)
        end = today()
        class_days = self.presences.class_days(user.course, user.turn, start, end)
        attended = self.presences.attended_days(user.id, start, end)
        return sorted(class_days - attended)

    def _get_user(self, user_id: int) -> User:
        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")
        return user
