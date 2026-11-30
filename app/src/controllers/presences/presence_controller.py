from fastapi import APIRouter, Depends, Response, status

from src.controllers.dependencies import get_presence_service
from src.schemas.presences.presence import AttendanceSummary, PresenceCreate, PresenceRead
from src.services.presences.presence_service import PresenceService

router = APIRouter(prefix="/users/{user_id}/presences", tags=["presences"])


@router.get(
    "",
    response_model=AttendanceSummary,
    summary="Dashboard do usuário",
)
def get_attendance(
    user_id: int,
    service: PresenceService = Depends(get_presence_service),
):
    return service.summary(user_id)


@router.post(
    "",
    response_model=PresenceRead,
    status_code=status.HTTP_201_CREATED,
    summary="Check presence",
)
def check_in(
    user_id: int,
    data: PresenceCreate,
    service: PresenceService = Depends(get_presence_service),
):
    return service.check_in(user_id, data)


@router.delete(
    "/{presence_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Exclui uma presença do usuário",
)
def delete_presence(
    user_id: int,
    presence_id: int,
    service: PresenceService = Depends(get_presence_service),
):
    service.delete(user_id, presence_id)
