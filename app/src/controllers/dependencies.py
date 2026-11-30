from fastapi import Depends
from sqlalchemy.orm import Session

from src.database.connection import get_db
from src.repositories.presences.presence_repository import PresenceRepository
from src.repositories.subjects.subject_repository import SubjectRepository
from src.repositories.users.user_repository import UserRepository
from src.services.auth.auth_service import AuthService
from src.services.presences.presence_service import PresenceService
from src.services.subjects.subject_service import SubjectService
from src.services.users.user_service import UserService


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db))


def get_presence_service(db: Session = Depends(get_db)) -> PresenceService:
    return PresenceService(UserRepository(db), PresenceRepository(db), SubjectRepository(db))


def get_user_service(
    db: Session = Depends(get_db),
    presence_service: PresenceService = Depends(get_presence_service),
) -> UserService:
    return UserService(UserRepository(db), SubjectRepository(db), presence_service)


def get_subject_service(
    db: Session = Depends(get_db),
    presence_service: PresenceService = Depends(get_presence_service),
) -> SubjectService:
    return SubjectService(
        SubjectRepository(db),
        UserRepository(db),
        PresenceRepository(db),
        presence_service,
    )
