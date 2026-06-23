from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services.audit_service import AuditService


class AuthService:
    def __init__(self, database: Session) -> None:
        self.database = database
        self.users = UserRepository(database)
        self.audit = AuditService(database)

    def register(self, payload: RegisterRequest, ip_address: str | None) -> User:
        if self.users.get_by_email(str(payload.email)) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered.",
            )
        user = self.users.create(
            User(
                full_name=payload.full_name.strip(),
                email=str(payload.email).lower(),
                hashed_password=hash_password(payload.password),
                role=UserRole.SALES_AGENT,
            )
        )
        self.audit.log(
            user_id=user.id,
            action="user.registered",
            entity_type="user",
            entity_id=user.id,
            ip_address=ip_address,
            commit=True,
        )
        return user

    def login(self, payload: LoginRequest, ip_address: str | None) -> TokenResponse:
        user = self.users.get_by_email(str(payload.email))
        if user is None or not verify_password(payload.password, user.hashed_password):
            self.audit.log(
                user_id=user.id if user else None,
                action="auth.login_failed",
                entity_type="auth",
                metadata={"email": str(payload.email).lower()},
                ip_address=ip_address,
                commit=True,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            self.audit.log(
                user_id=user.id,
                action="access_denied",
                entity_type="auth",
                metadata={"reason": "inactive_user"},
                ip_address=ip_address,
                commit=True,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is inactive.",
            )
        self.audit.log(
            user_id=user.id,
            action="auth.login",
            entity_type="auth",
            ip_address=ip_address,
            commit=True,
        )
        return TokenResponse(access_token=create_access_token(user.id))
