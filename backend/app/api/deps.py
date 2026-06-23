from collections.abc import Callable, Generator
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import get_db as get_database_session
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.services.audit_service import AuditService


def get_db() -> Generator[Session, None, None]:
    """Provide a database session for request dependencies."""
    yield from get_database_session()


bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str | None:
    settings = get_settings()
    if settings.trust_proxy_headers:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",", maxsplit=1)[0].strip()
    return request.client.host if request.client else None


def _record_denial(
    database: Session,
    request: Request,
    *,
    user_id: object | None,
    reason: str,
) -> None:
    AuditService(database).log(
        user_id=user_id if isinstance(user_id, UUID) else None,
        action="access_denied",
        entity_type="auth",
        metadata={"reason": reason},
        ip_address=get_client_ip(request),
        commit=True,
    )


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    database: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        _record_denial(database, request, user_id=None, reason="missing_bearer_token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        user_id = decode_access_token(credentials.credentials)
    except ValueError:
        _record_denial(database, request, user_id=None, reason="invalid_access_token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        ) from None
    user = UserRepository(database).get(user_id)
    if user is None or not user.is_active:
        _record_denial(database, request, user_id=user_id, reason="inactive_or_missing_user")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
    """Return a dependency that checks database-backed roles server-side."""

    def role_guard(
        request: Request,
        current_user: User = Depends(get_current_user),
        database: Session = Depends(get_db),
    ) -> User:
        if current_user.role not in allowed_roles:
            AuditService(database).log(
                user_id=current_user.id,
                action="access_denied",
                entity_type="authorization",
                metadata={
                    "required_roles": [role.value for role in allowed_roles],
                    "current_role": current_user.role.value,
                },
                ip_address=get_client_ip(request),
                commit=True,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )
        return current_user

    return role_guard
