from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from src.database.transaction import commit_or_raise_duplicate
from src.models.presences.presence import Presence
from src.models.subjects.subject import Subject, SubjectProfessor, SubjectStudent
from src.models.users.user import User


class SubjectRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, subject_id: int) -> Subject | None:
        return self.db.get(Subject, subject_id)

    def list_all(self) -> list[Subject]:
        return list(self.db.scalars(select(Subject).order_by(Subject.name)))

    def list_for_user(self, user_id: int) -> list[Subject]:
        """Disciplinas em que o usuario esta vinculado como professor ou como aluno."""
        as_professor = select(SubjectProfessor.subject_id).where(SubjectProfessor.user_id == user_id)
        as_student = select(SubjectStudent.subject_id).where(SubjectStudent.user_id == user_id)
        stmt = (
            select(Subject)
            .where(Subject.id.in_(as_professor) | Subject.id.in_(as_student))
            .order_by(Subject.name)
        )
        return list(self.db.scalars(stmt))

    def professors(self, subject_id: int) -> list[User]:
        stmt = (
            select(User)
            .join(SubjectProfessor, SubjectProfessor.user_id == User.id)
            .where(SubjectProfessor.subject_id == subject_id)
            .order_by(User.full_name)
        )
        return list(self.db.scalars(stmt))

    def students(self, subject_id: int) -> list[User]:
        stmt = (
            select(User)
            .join(SubjectStudent, SubjectStudent.user_id == User.id)
            .where(SubjectStudent.subject_id == subject_id)
            .order_by(User.full_name)
        )
        return list(self.db.scalars(stmt))

    def count_students(self, subject_id: int) -> int:
        stmt = select(func.count()).select_from(SubjectStudent).where(
            SubjectStudent.subject_id == subject_id
        )
        return self.db.scalar(stmt) or 0

    def count_professors(self, subject_id: int) -> int:
        stmt = select(func.count()).select_from(SubjectProfessor).where(
            SubjectProfessor.subject_id == subject_id
        )
        return self.db.scalar(stmt) or 0

    def enrollments_of_student(self, user_id: int) -> list[tuple[Subject, datetime]]:
        """Disciplinas do aluno com a data de matricula."""
        stmt = (
            select(Subject, SubjectStudent.created_at)
            .join(SubjectStudent, SubjectStudent.subject_id == Subject.id)
            .where(SubjectStudent.user_id == user_id)
            .order_by(Subject.name)
        )
        return [(subject, enrolled_at) for subject, enrolled_at in self.db.execute(stmt)]

    def enrolled_students(self, subject_id: int) -> list[tuple[User, datetime]]:
        """Alunos da disciplina com a data de matricula."""
        stmt = (
            select(User, SubjectStudent.created_at)
            .join(SubjectStudent, SubjectStudent.user_id == User.id)
            .where(SubjectStudent.subject_id == subject_id)
            .order_by(User.full_name)
        )
        return [(user, enrolled_at) for user, enrolled_at in self.db.execute(stmt)]

    def enrollments_of_students(self, user_ids: list[int]) -> list[tuple[int, int, datetime]]:
        """Matriculas (usuario, disciplina, data de matricula) dos alunos informados."""
        stmt = select(SubjectStudent.user_id, SubjectStudent.subject_id, SubjectStudent.created_at).where(
            SubjectStudent.user_id.in_(user_ids)
        )
        return [(user_id, subject_id, enrolled_at) for user_id, subject_id, enrolled_at in self.db.execute(stmt)]

    def has_links(self, user_id: int) -> bool:
        """Se o usuario esta vinculado a alguma disciplina, como professor ou como aluno."""
        as_professor = select(SubjectProfessor.subject_id).where(SubjectProfessor.user_id == user_id)
        as_student = select(SubjectStudent.subject_id).where(SubjectStudent.user_id == user_id)
        return (
            self.db.scalar(as_professor.limit(1)) is not None
            or self.db.scalar(as_student.limit(1)) is not None
        )

    def sole_professor_subjects(self, user_id: int) -> list[Subject]:
        """Disciplinas em que o usuario e o unico professor vinculado."""
        single = (
            select(SubjectProfessor.subject_id)
            .group_by(SubjectProfessor.subject_id)
            .having(func.count() == 1)
        )
        stmt = (
            select(Subject)
            .join(SubjectProfessor, SubjectProfessor.subject_id == Subject.id)
            .where(
                SubjectProfessor.user_id == user_id,
                Subject.id.in_(single),
            )
            .order_by(Subject.name)
        )
        return list(self.db.scalars(stmt))

    def is_professor_of(self, subject_id: int, user_id: int) -> bool:
        return self.db.get(SubjectProfessor, (subject_id, user_id)) is not None

    def is_student_of(self, subject_id: int, user_id: int) -> bool:
        return self.db.get(SubjectStudent, (subject_id, user_id)) is not None

    def add(self, subject: Subject, professor_id: int) -> Subject:
        self.db.add(subject)
        self.db.flush()
        self.db.add(SubjectProfessor(subject_id=subject.id, user_id=professor_id))
        commit_or_raise_duplicate(self.db)
        self.db.refresh(subject)
        return subject

    def save(self, subject: Subject) -> Subject:
        commit_or_raise_duplicate(self.db)
        self.db.refresh(subject)
        return subject

    def delete(self, subject: Subject) -> None:
        self.db.execute(delete(Presence).where(Presence.subject_id == subject.id))
        self.db.execute(delete(SubjectProfessor).where(SubjectProfessor.subject_id == subject.id))
        self.db.execute(delete(SubjectStudent).where(SubjectStudent.subject_id == subject.id))
        self.db.delete(subject)
        self.db.commit()

    def add_professor(self, subject_id: int, user_id: int) -> None:
        self.db.add(SubjectProfessor(subject_id=subject_id, user_id=user_id))
        commit_or_raise_duplicate(self.db)

    def remove_professor(self, subject_id: int, user_id: int) -> bool:
        result = self.db.execute(
            delete(SubjectProfessor).where(
                SubjectProfessor.subject_id == subject_id,
                SubjectProfessor.user_id == user_id,
            )
        )
        self.db.commit()
        return result.rowcount > 0

    def add_student(self, subject_id: int, user_id: int) -> None:
        self.db.add(SubjectStudent(subject_id=subject_id, user_id=user_id))
        commit_or_raise_duplicate(self.db)

    def remove_student(self, subject_id: int, user_id: int) -> bool:
        result = self.db.execute(
            delete(SubjectStudent).where(
                SubjectStudent.subject_id == subject_id,
                SubjectStudent.user_id == user_id,
            )
        )
        self.db.commit()
        return result.rowcount > 0
