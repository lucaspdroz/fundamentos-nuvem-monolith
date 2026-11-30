from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from src.database.transaction import commit_or_raise_duplicate
from src.models.presences.presence import Presence
from src.models.subjects.subject import SubjectProfessor, SubjectStudent
from src.models.users.user import User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_by_registration(self, registration: str) -> User | None:
        return self.db.scalar(select(User).where(User.registration == registration))

    def list_users(
        self,
        course: str | None = None,
        turn: str | None = None,
        professor: bool | None = None,
    ) -> list[User]:
        """Usuarios em ordem alfabetica, com filtros opcionais."""
        stmt = select(User)
        if course:
            stmt = stmt.where(User.course == course)
        if turn:
            stmt = stmt.where(User.turn == turn)
        if professor is not None:
            stmt = stmt.where(User.professor.is_(professor))
        return list(self.db.scalars(stmt.order_by(User.full_name)))

    def add(self, user: User) -> User:
        self.db.add(user)
        commit_or_raise_duplicate(self.db)
        self.db.refresh(user)
        return user

    def save(self, user: User) -> User:
        commit_or_raise_duplicate(self.db)
        self.db.refresh(user)
        return user

    def delete(self, user: User) -> None:
        self.db.execute(delete(Presence).where(Presence.user_id == user.id))
        self.db.execute(
            update(Presence).where(Presence.reviewed_by == user.id).values(reviewed_by=None)
        )
        self.db.execute(delete(SubjectProfessor).where(SubjectProfessor.user_id == user.id))
        self.db.execute(delete(SubjectStudent).where(SubjectStudent.user_id == user.id))
        self.db.delete(user)
        self.db.commit()
