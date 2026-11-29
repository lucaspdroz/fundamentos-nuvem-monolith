import logging

from src.core.exceptions import NotFoundError
from src.models.users.user import User
from src.repositories.users.user_repository import UserRepository
from src.schemas.auth.login import LoginRequest

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    def login(self, data: LoginRequest) -> User:
        user = self.users.get_by_registration(data.registration)
        if user is None:
            raise NotFoundError("Matrícula não cadastrada")
        logger.info(
            "Login realizado",
            extra={
                "event": "auth.login",
                "user_id": user.id,
                "registration": user.registration,
                "professor": user.professor,
            },
        )
        return user
