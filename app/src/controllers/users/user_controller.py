from fastapi import APIRouter, Depends, Response, status

from src.controllers.dependencies import get_user_service
from src.schemas.users.user import (
    UserCreate,
    UserOverview,
    UserRead,
    UserUpdate,
)
from src.services.users.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "",
    response_model=list[UserOverview],
    summary="Lista usuários (?professor=false traz só alunos)",
)
def list_users(
    course: str | None = None,
    turn: str | None = None,
    professor: bool | None = None,
    service: UserService = Depends(get_user_service),
):
    return service.list_overview(course, turn, professor)


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    data: UserCreate,
    service: UserService = Depends(get_user_service),
):
    return service.create(data)


@router.get(
    "/{user_id}",
    response_model=UserRead,
)
def get_user(
    user_id: int,
    service: UserService = Depends(get_user_service),
):
    return service.get(user_id)


@router.put(
    "/{user_id}",
    response_model=UserRead,
)
def update_user(
    user_id: int,
    data: UserUpdate,
    service: UserService = Depends(get_user_service),
):
    return service.update(user_id, data)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Exclui o usuário e as presenças dele",
)
def delete_user(
    user_id: int,
    service: UserService = Depends(get_user_service),
):
    service.delete(user_id)
