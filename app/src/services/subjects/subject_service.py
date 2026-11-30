import logging
from datetime import date

from src.core.clock import to_local_date, today
from src.core.exceptions import (
    ConflictError,
    DuplicateRecordError,
    ForbiddenError,
    NotFoundError,
    UnprocessableError,
)
from src.models.presences.presence import PRESENCE_APPROVED, PRESENCE_PENDING
from src.models.subjects.subject import Subject
from src.models.users.user import User
from src.repositories.presences.presence_repository import PresenceRepository
from src.repositories.subjects.subject_repository import SubjectRepository
from src.repositories.users.user_repository import UserRepository
from src.schemas.presences.presence import PresenceRead
from src.schemas.subjects.subject import (
    AttendanceCreate,
    AttendanceEntry,
    PresenceReview,
    SubjectAttendance,
    SubjectCreate,
    SubjectMember,
    SubjectRead,
    SubjectSummary,
    SubjectUpdate,
)
from src.services.presences.presence_service import PresenceService

logger = logging.getLogger(__name__)


class SubjectService:
    def __init__(
        self,
        subjects: SubjectRepository,
        users: UserRepository,
        presences: PresenceRepository,
        presence_service: PresenceService,
    ) -> None:
        self.subjects = subjects
        self.users = users
        self.presences = presences
        self.presence_service = presence_service

    def create(self, data: SubjectCreate) -> SubjectRead:
        professor = self._get_professor(data.professor_id)
        subject = self.subjects.add(Subject(name=data.name), professor.id)
        logger.info(
            "Disciplina criada",
            extra={
                "event": "subject.created",
                "subject_id": subject.id,
                "subject": subject.name,
                "professor_id": professor.id,
            },
        )
        return self.detail(subject.id)

    def list_subjects(self, user_id: int | None) -> list[SubjectSummary]:
        subjects = self.subjects.list_for_user(user_id) if user_id else self.subjects.list_all()
        return [
            SubjectSummary(
                id=subject.id,
                name=subject.name,
                professors=self._members(self.subjects.professors(subject.id)),
                students_count=self.subjects.count_students(subject.id),
            )
            for subject in subjects
        ]

    def detail(self, subject_id: int) -> SubjectRead:
        subject = self._get_subject(subject_id)
        return SubjectRead(
            id=subject.id,
            name=subject.name,
            created_at=subject.created_at,
            updated_at=subject.updated_at,
            professors=self._members(self.subjects.professors(subject.id)),
            students=self._members(self.subjects.students(subject.id)),
        )

    def update(self, subject_id: int, data: SubjectUpdate) -> SubjectRead:
        subject = self._get_subject(subject_id)
        subject.name = data.name
        self.subjects.save(subject)
        logger.info(
            "Disciplina atualizada",
            extra={
                "event": "subject.updated",
                "subject_id": subject.id,
                "subject": subject.name,
            },
        )
        return self.detail(subject.id)

    def delete(self, subject_id: int) -> None:
        subject = self._get_subject(subject_id)
        name = subject.name
        self.subjects.delete(subject)
        logger.info(
            "Disciplina excluída",
            extra={
                "event": "subject.deleted",
                "subject_id": subject_id,
                "subject": name,
            },
        )

    def add_professor(self, subject_id: int, user_id: int) -> SubjectRead:
        subject = self._get_subject(subject_id)
        professor = self._get_professor(user_id)
        try:
            self.subjects.add_professor(subject.id, professor.id)
        except DuplicateRecordError:
            raise ConflictError("Professor já vinculado a esta disciplina") from None
        self._log_member("subject.professor_added", subject, professor)
        return self.detail(subject.id)

    def remove_professor(self, subject_id: int, user_id: int) -> SubjectRead:
        subject = self._get_subject(subject_id)
        if not self.subjects.is_professor_of(subject.id, user_id):
            raise NotFoundError("Professor não vinculado a esta disciplina")
        if self.subjects.count_professors(subject.id) <= 1:
            raise ConflictError("A disciplina precisa de pelo menos um professor")
        self.subjects.remove_professor(subject.id, user_id)
        self._log_member("subject.professor_removed", subject, self._get_user(user_id))
        return self.detail(subject.id)

    def add_student(self, subject_id: int, user_id: int) -> SubjectRead:
        subject = self._get_subject(subject_id)
        student = self._get_user(user_id)
        if student.professor:
            raise UnprocessableError("Somente alunos podem ser vinculados como alunos")
        try:
            self.subjects.add_student(subject.id, student.id)
        except DuplicateRecordError:
            raise ConflictError("Aluno já vinculado a esta disciplina") from None
        self._log_member("subject.student_added", subject, student)
        return self.detail(subject.id)

    def remove_student(self, subject_id: int, user_id: int) -> SubjectRead:
        subject = self._get_subject(subject_id)
        if not self.subjects.remove_student(subject.id, user_id):
            raise NotFoundError("Aluno não vinculado a esta disciplina")
        self._log_member("subject.student_removed", subject, self._get_user(user_id))
        return self.detail(subject.id)

    def attendance(self, subject_id: int, day: date | None) -> SubjectAttendance:
        """Chamada da disciplina no dia: alunos ja matriculados naquele dia (ou com registro nele)."""
        subject = self._get_subject(subject_id)
        target_day = day or today()
        by_user = {p.user_id: p for p in self.presences.list_for_subject_on(subject.id, target_day)}
        entries = []
        for student, enrolled_at in self.subjects.enrolled_students(subject.id):
            presence = by_user.get(student.id)
            if presence is None and to_local_date(enrolled_at) > target_day:
                continue
            entries.append(
                AttendanceEntry(
                    user_id=student.id,
                    registration=student.registration,
                    full_name=student.full_name,
                    avatar=student.avatar,
                    present=presence is not None and presence.status == PRESENCE_APPROVED,
                    status=presence.status if presence else None,
                    presence_id=presence.id if presence else None,
                    presence=presence.presence if presence else None,
                    room=presence.room if presence else None,
                )
            )
        return SubjectAttendance(
            subject_id=subject.id,
            subject_name=subject.name,
            day=target_day,
            present_count=sum(1 for e in entries if e.present),
            pending_count=sum(1 for e in entries if e.status == PRESENCE_PENDING),
            total_students=len(entries),
            students=entries,
        )

    def register_attendance(self, subject_id: int, data: AttendanceCreate) -> PresenceRead:
        """Chamada feita pelo professor: professor e aluno precisam estar vinculados a disciplina."""
        subject = self._get_subject(subject_id)
        professor = self._get_professor(data.professor_id)
        if not self.subjects.is_professor_of(subject.id, professor.id):
            raise ForbiddenError("Professor não está vinculado a esta disciplina")
        student = self._get_user(data.student_id)
        if not self.subjects.is_student_of(subject.id, student.id):
            raise ForbiddenError("Aluno não está vinculado a esta disciplina")
        presence = self.presence_service.register(
            student,
            subject,
            data.room,
            registered_by=professor,
            approved=True,
        )
        return self.presence_service.to_read(presence, subject.name)

    def review_attendance(self, subject_id: int, presence_id: int, data: PresenceReview) -> PresenceRead:
        """Professor vinculado aprova ou recusa um registro de presenca da disciplina."""
        subject = self._get_subject(subject_id)
        professor = self._get_professor(data.professor_id)
        if not self.subjects.is_professor_of(subject.id, professor.id):
            raise ForbiddenError("Professor não está vinculado a esta disciplina")
        presence = self.presences.get_for_subject(presence_id, subject.id)
        if presence is None:
            raise NotFoundError("Presença não encontrada nesta disciplina")
        presence = self.presence_service.review(presence, professor, data.status)
        return self.presence_service.to_read(presence, subject.name)

    @staticmethod
    def _members(users: list[User]) -> list[SubjectMember]:
        return [SubjectMember.model_validate(user) for user in users]

    def _log_member(self, event: str, subject: Subject, user: User) -> None:
        logger.info(
            "Vínculo de disciplina alterado",
            extra={
                "event": event,
                "subject_id": subject.id,
                "subject": subject.name,
                "user_id": user.id,
                "registration": user.registration,
            },
        )

    def _get_subject(self, subject_id: int) -> Subject:
        subject = self.subjects.get_by_id(subject_id)
        if subject is None:
            raise NotFoundError("Disciplina não encontrada")
        return subject

    def _get_user(self, user_id: int) -> User:
        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")
        return user

    def _get_professor(self, user_id: int) -> User:
        user = self._get_user(user_id)
        if not user.professor:
            raise UnprocessableError("O usuário informado não é professor")
        return user
