import logging

from src.core.config import settings
from src.core.exceptions import ConflictError, DuplicateRecordError, NotFoundError
from src.models.users.user import User
from src.repositories.users.user_repository import UserRepository
from src.schemas.users.user import (
    AttendanceStatus,
    UserCreate,
    UserOverview,
    UserUpdate,
)
from src.services.presences.presence_service import PresenceService

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self, users: UserRepository, presence_service: PresenceService) -> None:
        self.users = users
        self.presence_service = presence_service

    def get(self, user_id: int) -> User:
        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")
        return user

    def create(self, data: UserCreate) -> User:
        if self.users.get_by_registration(data.registration) is not None:
            raise ConflictError("Matrícula já cadastrada")
        try:
            user = self.users.add(User(**data.model_dump()))
        except DuplicateRecordError:
            raise ConflictError("Matrícula já cadastrada") from None
        logger.info(
            "Usuário cadastrado",
            extra={
                "event": "user.created",
                "user_id": user.id,
                "registration": user.registration,
                "course": user.course,
                "turn": user.turn,
                "professor": user.professor,
            },
        )
        return user

    def update(self, user_id: int, data: UserUpdate) -> User:
        user = self.get(user_id)
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(user, field, value)
        user = self.users.save(user)
        logger.info(
            "Usuário atualizado",
            extra={
                "event": "user.updated",
                "user_id": user.id,
                "registration": user.registration,
            },
        )
        return user

    def delete(self, user_id: int) -> None:
        user = self.get(user_id)
        registration = user.registration
        self.users.delete(user)
        logger.info(
            "Usuário excluído",
            extra={
                "event": "user.deleted",
                "user_id": user_id,
                "registration": registration,
            },
        )

    def list_overview(
        self,
        course: str | None,
        turn: str | None,
        professor: bool | None,
    ) -> list[UserOverview]:
        """Usuarios em ordem alfabetica com a presenca do dia; alunos trazem faltas e status."""
        overview = []
        for user in self.users.list_users(course, turn, professor):
            present_today = self.presence_service.is_present_today(user)
            absences = None if user.professor else self.presence_service.count_absences(user)
            overview.append(
                UserOverview(
                    id=user.id,
                    registration=user.registration,
                    full_name=user.full_name,
                    avatar=user.avatar,
                    course=user.course,
                    turn=user.turn,
                    professor=user.professor,
                    present_today=present_today,
                    total_absences=absences,
                    status=None if absences is None else self._status(present_today, absences),
                )
            )
        return overview

    @staticmethod
    def _status(present_today: bool, absences: int) -> AttendanceStatus:
        if absences > settings.absence_limit:
            return "warning"
        if present_today:
            return "present"
        return "default"
