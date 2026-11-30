from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PresenceStatus = Literal["pending", "approved", "rejected"]


class PresenceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    subject_id: int
    room: str = Field(min_length=1, max_length=50)


class PresenceRead(BaseModel):
    """Registro de presenca: sala, disciplina, horario (presence) e status de aprovacao."""

    id: int
    subject_id: int
    subject_name: str
    presence: datetime
    room: str
    status: PresenceStatus
    reviewed_by: int | None
    reviewed_at: datetime | None
    created_at: datetime


class SubjectAbsences(BaseModel):
    subject_id: int
    subject_name: str
    total_absences: int
    absences: list[date]


class AttendanceSummary(BaseModel):
    """Dados do dashboard: presencas e faltas por disciplina (professor nao tem faltas)."""

    user_id: int
    registration: str
    professor: bool
    present_today: bool
    total_absences: int
    subjects: list[SubjectAbsences]
    presences: list[PresenceRead]
