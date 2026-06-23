import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_db, require_roles
from app.models.user import User, UserRole
from app.schemas.user import UserRead, UserRoleUpdate, UserStatusUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])
DatabaseSession = Annotated[Session, Depends(get_db)]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


@router.get("", response_model=list[UserRead])
def list_users(database: DatabaseSession, _: AdminUser) -> list[UserRead]:
    return UserService(database).list_users()


@router.patch("/{user_id}/role", response_model=UserRead)
def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdate,
    request: Request,
    database: DatabaseSession,
    admin: AdminUser,
) -> UserRead:
    return UserService(database).change_role(
        actor=admin,
        user_id=user_id,
        role=payload.role,
        ip_address=get_client_ip(request),
    )


@router.patch("/{user_id}/status", response_model=UserRead)
def update_user_status(
    user_id: uuid.UUID,
    payload: UserStatusUpdate,
    request: Request,
    database: DatabaseSession,
    admin: AdminUser,
) -> UserRead:
    return UserService(database).change_status(
        actor=admin,
        user_id=user_id,
        is_active=payload.is_active,
        ip_address=get_client_ip(request),
    )
