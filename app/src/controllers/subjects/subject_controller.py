from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status

from src.controllers.dependencies import get_subject_service
from src.schemas.presences.presence import PresenceRead
from src.schemas.subjects.subject import (
    AttendanceCreate,
    PresenceReview,
    SubjectAttendance,
    SubjectCreate,
    SubjectMemberAdd,
    SubjectRead,
    SubjectSummary,
    SubjectUpdate,
)
from src.services.subjects.subject_service import SubjectService

router = APIRouter(prefix="/subjects", tags=["subjects"])


@router.get(
    "",
    response_model=list[SubjectSummary],
    summary="Lista disciplinas (?user_id= traz as do professor ou aluno)",
)
def list_subjects(
    user_id: int | None = None,
    service: SubjectService = Depends(get_subject_service),
):
    return service.list_subjects(user_id)


@router.post(
    "",
    response_model=SubjectRead,
    status_code=status.HTTP_201_CREATED,
    summary="Cria a disciplina e vincula o professor que criou",
)
def create_subject(
    data: SubjectCreate,
    service: SubjectService = Depends(get_subject_service),
):
    return service.create(data)


@router.get(
    "/{subject_id}",
    response_model=SubjectRead,
)
def get_subject(
    subject_id: int,
    service: SubjectService = Depends(get_subject_service),
):
    return service.detail(subject_id)


@router.put(
    "/{subject_id}",
    response_model=SubjectRead,
)
def update_subject(
    subject_id: int,
    data: SubjectUpdate,
    service: SubjectService = Depends(get_subject_service),
):
    return service.update(subject_id, data)


@router.delete(
    "/{subject_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Exclui a disciplina, os vínculos e as presenças dela",
)
def delete_subject(
    subject_id: int,
    service: SubjectService = Depends(get_subject_service),
):
    service.delete(subject_id)


@router.post(
    "/{subject_id}/professors",
    response_model=SubjectRead,
    status_code=status.HTTP_201_CREATED,
)
def add_professor(
    subject_id: int,
    data: SubjectMemberAdd,
    service: SubjectService = Depends(get_subject_service),
):
    return service.add_professor(subject_id, data.user_id)


@router.delete(
    "/{subject_id}/professors/{user_id}",
    response_model=SubjectRead,
)
def remove_professor(
    subject_id: int,
    user_id: int,
    service: SubjectService = Depends(get_subject_service),
):
    return service.remove_professor(subject_id, user_id)


@router.post(
    "/{subject_id}/students",
    response_model=SubjectRead,
    status_code=status.HTTP_201_CREATED,
)
def add_student(
    subject_id: int,
    data: SubjectMemberAdd,
    service: SubjectService = Depends(get_subject_service),
):
    return service.add_student(subject_id, data.user_id)


@router.delete(
    "/{subject_id}/students/{user_id}",
    response_model=SubjectRead,
)
def remove_student(
    subject_id: int,
    user_id: int,
    service: SubjectService = Depends(get_subject_service),
):
    return service.remove_student(subject_id, user_id)


@router.get(
    "/{subject_id}/attendance",
    response_model=SubjectAttendance,
    summary="Chamada do dia (?date=AAAA-MM-DD; padrão: hoje)",
)
def get_attendance(
    subject_id: int,
    day: date | None = Query(default=None, alias="date"),
    service: SubjectService = Depends(get_subject_service),
):
    return service.attendance(subject_id, day)


@router.post(
    "/{subject_id}/attendance",
    response_model=PresenceRead,
    status_code=status.HTTP_201_CREATED,
    summary="Professor registra a presença de um aluno da disciplina",
)
def register_attendance(
    subject_id: int,
    data: AttendanceCreate,
    service: SubjectService = Depends(get_subject_service),
):
    return service.register_attendance(subject_id, data)


@router.put(
    "/{subject_id}/attendance/{presence_id}/review",
    response_model=PresenceRead,
    summary="Professor aprova ou recusa um registro de presença",
)
def review_attendance(
    subject_id: int,
    presence_id: int,
    data: PresenceReview,
    service: SubjectService = Depends(get_subject_service),
):
    return service.review_attendance(subject_id, presence_id, data)
