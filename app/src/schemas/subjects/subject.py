from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SubjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=150)
    professor_id: int


class SubjectUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=150)


class SubjectMemberAdd(BaseModel):
    user_id: int


class SubjectMember(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    registration: str
    full_name: str
    avatar: str
    course: str
    turn: str


class SubjectSummary(BaseModel):
    """Item da listagem de disciplinas."""

    id: int
    name: str
    professors: list[SubjectMember]
    students_count: int


class SubjectRead(BaseModel):
    """Disciplina com os professores e alunos vinculados."""

    id: int
    name: str
    created_at: datetime
    updated_at: datetime
    professors: list[SubjectMember]
    students: list[SubjectMember]


class AttendanceCreate(BaseModel):
    """Chamada feita pelo professor para um aluno da disciplina."""

    model_config = ConfigDict(str_strip_whitespace=True)

    professor_id: int
    student_id: int
    room: str = Field(min_length=1, max_length=50)


class PresenceReview(BaseModel):
    """Avaliacao do professor sobre um registro de presenca."""

    professor_id: int
    status: Literal["approved", "rejected"]


class AttendanceEntry(BaseModel):
    """Aluno na chamada do dia: present so e true quando a presenca esta aprovada."""

    user_id: int
    registration: str
    full_name: str
    avatar: str
    present: bool
    status: Literal["pending", "approved", "rejected"] | None
    presence_id: int | None
    presence: datetime | None
    room: str | None


class SubjectAttendance(BaseModel):
    """Chamada da disciplina em um dia."""

    subject_id: int
    subject_name: str
    day: date
    present_count: int
    pending_count: int
    total_students: int
    students: list[AttendanceEntry]
