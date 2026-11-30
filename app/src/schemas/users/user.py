from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Turn = Literal["Manhã", "Tarde", "Noite"]
Course = Literal[
    "Análise e Desenvolvimento de Sistemas",
    "Ciência da Computação",
    "Engenharia de Software",
    "Sistemas de Informação",
    "Não se aplica",
]
AttendanceStatus = Literal["present", "warning", "default"]


class UserBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=3, max_length=150)
    avatar: str = Field(min_length=1, max_length=500)
    course: Course
    turn: Turn
    professor: bool = False


class UserCreate(UserBase):
    registration: str = Field(min_length=4, max_length=50)


class UserUpdate(UserBase):
    professor: bool | None = None


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    registration: str
    course: str
    turn: str
    created_at: datetime
    updated_at: datetime


class UserOverview(BaseModel):
    """Linha da listagem: alunos trazem faltas e status; professores trazem null nesses campos."""

    id: int
    registration: str
    full_name: str
    avatar: str
    course: str
    turn: str
    professor: bool
    present_today: bool
    total_absences: int | None
    status: AttendanceStatus | None
