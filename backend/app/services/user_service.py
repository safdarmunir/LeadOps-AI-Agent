import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.services.audit_service import AuditService


class UserService:
    def __init__(self, database: Session) -> None:
        self.users = UserRepository(database)
        self.audit = AuditService(database)

    def list_users(self) -> list[User]:
        return self.users.list()

    def get_user(self, user_id: uuid.UUID) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        return user

    def change_role(
        self,
        *,
        actor: User,
        user_id: uuid.UUID,
        role: UserRole,
        ip_address: str | None,
    ) -> User:
        user = self.get_user(user_id)
        previous_role = user.role.value
        user.role = role
        updated = self.users.update(user)
        self.audit.log(
            user_id=actor.id,
            action="user.role_changed",
            entity_type="user",
            entity_id=user.id,
            metadata={"previous_role": previous_role, "new_role": role.value},
            ip_address=ip_address,
            commit=True,
        )
        return updated

    def change_status(
        self,
        *,
        actor: User,
        user_id: uuid.UUID,
        is_active: bool,
        ip_address: str | None,
    ) -> User:
        user = self.get_user(user_id)
        user.is_active = is_active
        updated = self.users.update(user)
        self.audit.log(
            user_id=actor.id,
            action="user.status_changed",
            entity_type="user",
            entity_id=user.id,
            metadata={"is_active": is_active},
            ip_address=ip_address,
            commit=True,
        )
        return updated
