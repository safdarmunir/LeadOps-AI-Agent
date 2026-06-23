import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def create(self, user: User) -> User:
        self.database.add(user)
        self.database.commit()
        self.database.refresh(user)
        return user

    def get(self, user_id: uuid.UUID) -> User | None:
        return self.database.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.database.scalar(select(User).where(User.email == email.lower()))

    def list(self) -> list[User]:
        return list(self.database.scalars(select(User).order_by(User.created_at.desc())))

    def update(self, user: User) -> User:
        self.database.add(user)
        self.database.commit()
        self.database.refresh(user)
        return user
