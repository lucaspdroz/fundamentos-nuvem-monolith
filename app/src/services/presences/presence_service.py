import logging
from datetime import date, datetime

from src.core.clock import now, to_local_date, today
from src.core.exceptions import (
    ConflictError,
    DuplicateRecordError,
    ForbiddenError,
    NotFoundError,
)
from src.models.presences.presence import PRESENCE_APPROVED, PRESENCE_PENDING, Presence
from src.models.subjects.subject import Subject
from src.models.users.user import User
from src.repositories.presences.presence_repository import PresenceRepository
from src.repositories.subjects.subject_repository import SubjectRepository
from src.repositories.users.user_repository import UserRepository
from src.schemas.presences.presence import (
    AttendanceSummary,
    PresenceCreate,
    PresenceRead,
    SubjectAbsences,
)

logger = logging.getLogger(__name__)


class PresenceService:
    def __init__(
        self,
        users: UserRepository,
        presences: PresenceRepository,
        subjects: SubjectRepository,
    ) -> None:
        self.users = users
        self.presences = presences
        self.subjects = subjects

    def check_in(self, user_id: int, data: PresenceCreate) -> PresenceRead:
        """Presenca registrada pelo proprio aluno: fica pendente ate um professor da disciplina avaliar."""
        user = self._get_user(user_id)
        subject = self._get_subject(data.subject_id)
        if not self.subjects.is_student_of(subject.id, user.id):
            raise ForbiddenError("Aluno não está vinculado a esta disciplina")
        presence = self.register(user, subject, data.room, registered_by=user, approved=False)
        return self.to_read(presence, subject.name)

    def register(
        self,
        user: User,
        subject: Subject,
        room: str,
        registered_by: User,
        approved: bool,
    ) -> Presence:
        current = now()

        if self.presences.exists_on(user.id, subject.id, current.date()):
            raise ConflictError("Presença de hoje já registrada nesta disciplina")

        try:
            presence = self.presences.add(
                Presence(
                    user_id=user.id,
                    subject_id=subject.id,
                    presence=current,
                    presence_date=current.date(),
                    room=room,
                    status=PRESENCE_APPROVED if approved else PRESENCE_PENDING,
                    reviewed_by=registered_by.id if approved else None,
                    reviewed_at=current if approved else None,
                    created_at=current,
                )
            )
        except DuplicateRecordError:
            raise ConflictError("Presença de hoje já registrada nesta disciplina") from None
        logger.info(
            "Presença registrada",
            extra={
                "event": "presence.checked_in",
                "user_id": user.id,
                "registration": user.registration,
                "subject_id": subject.id,
                "subject": subject.name,
                "room": presence.room,
                "status": presence.status,
                "registered_by": registered_by.id,
            },
        )
        return presence

    def review(self, presence: Presence, professor: User, status: str) -> Presence:
        """Professor aprova ou recusa um registro de presenca (de qualquer dia)."""
        presence.status = status
        presence.reviewed_by = professor.id
        presence.reviewed_at = now()
        presence = self.presences.save(presence)
        logger.info(
            "Presença avaliada",
            extra={
                "event": f"presence.{status}",
                "presence_id": presence.id,
                "user_id": presence.user_id,
                "subject_id": presence.subject_id,
                "presence_date": presence.presence_date,
                "reviewed_by": professor.id,
            },
        )
        return presence

    def delete(self, user_id: int, presence_id: int) -> None:
        user = self._get_user(user_id)
        presence = self.presences.get_for_user(presence_id, user.id)
        if presence is None:
            raise NotFoundError("Presença não encontrada")
        presence_date = presence.presence_date
        subject_id = presence.subject_id
        self.presences.delete(presence)
        logger.info(
            "Presença excluída",
            extra={
                "event": "presence.deleted",
                "user_id": user.id,
                "registration": user.registration,
                "subject_id": subject_id,
                "presence_date": presence_date,
            },
        )

    def summary(self, user_id: int) -> AttendanceSummary:
        user = self._get_user(user_id)
        subjects = self.subject_absences(user)
        return AttendanceSummary(
            user_id=user.id,
            registration=user.registration,
            professor=user.professor,
            present_today=self.is_present_today(user),
            total_absences=sum(s.total_absences for s in subjects),
            subjects=subjects,
            presences=[
                self.to_read(presence, subject_name)
                for presence, subject_name in self.presences.list_by_user(user.id)
            ],
        )

    def is_present_today(self, user: User) -> bool:
        return self.presences.approved_exists_on(user.id, today())

    def present_today_ids(self) -> set[int]:
        return self.presences.users_approved_on(today())

    def absence_counts(self, users: list[User]) -> dict[int, int]:
        """Total de faltas de varios alunos de uma vez (mesma regra de absence_dates, com poucas consultas)."""
        student_ids = [user.id for user in users if not user.professor]
        if not student_ids:
            return {}
        end = today()
        class_days = self.presences.class_days_by_subject(end)
        covered = self.presences.covered_days_by_user(student_ids, end)
        counts = dict.fromkeys(student_ids, 0)
        for user_id, subject_id, enrolled_at in self.subjects.enrollments_of_students(student_ids):
            start = to_local_date(enrolled_at)
            days = {day for day in class_days.get(subject_id, set()) if day >= start}
            counts[user_id] += len(days - covered.get((user_id, subject_id), set()))
        return counts

    def subject_absences(self, user: User) -> list[SubjectAbsences]:
        """Faltas por disciplina em que o aluno esta matriculado (professor nao tem faltas)."""
        if user.professor:
            return []
        result = []
        for subject, enrolled_at in self.subjects.enrollments_of_student(user.id):
            absences = self.absence_dates(user.id, subject.id, enrolled_at)
            result.append(
                SubjectAbsences(
                    subject_id=subject.id,
                    subject_name=subject.name,
                    total_absences=len(absences),
                    absences=absences,
                )
            )
        return result

    def absence_dates(self, user_id: int, subject_id: int, enrolled_at: datetime) -> list[date]:
        """Faltas = dias de aula da disciplina (desde a matricula, sem contar hoje) sem presenca aprovada.

        Como nao existe calendario de aulas, um "dia de aula" e qualquer dia com pelo menos
        uma presenca aprovada na disciplina (validada por um professor), para que o check-in
        de um aluno sozinho nao crie falta para os colegas. Presenca pendente nao conta como
        presenca nem como falta ate ser avaliada; presenca recusada conta como falta.
        """
        start = to_local_date(enrolled_at)
        end = today()
        class_days = self.presences.class_days(subject_id, start, end)
        attended = self.presences.attended_days(user_id, subject_id, start, end)
        pending = self.presences.pending_days(user_id, subject_id, start, end)
        return sorted(class_days - attended - pending)

    @staticmethod
    def to_read(presence: Presence, subject_name: str) -> PresenceRead:
        return PresenceRead(
            id=presence.id,
            subject_id=presence.subject_id,
            subject_name=subject_name,
            presence=presence.presence,
            room=presence.room,
            status=presence.status,
            reviewed_by=presence.reviewed_by,
            reviewed_at=presence.reviewed_at,
            created_at=presence.created_at,
        )

    def _get_user(self, user_id: int) -> User:
        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")
        return user

    def _get_subject(self, subject_id: int) -> Subject:
        subject = self.subjects.get_by_id(subject_id)
        if subject is None:
            raise NotFoundError("Disciplina não encontrada")
        return subject
