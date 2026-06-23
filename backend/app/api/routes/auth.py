from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, get_db
from app.core.config import get_settings
from app.core.rate_limit import InMemoryRateLimiter
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserRead
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
settings = get_settings()
auth_rate_limiter = InMemoryRateLimiter(
    max_attempts=settings.auth_rate_limit_attempts,
    window_seconds=settings.auth_rate_limit_window_seconds,
)


def enforce_auth_rate_limit(request: Request, email: str) -> None:
    key = f"{get_client_ip(request) or 'unknown'}:{email.lower()}"
    if not auth_rate_limiter.allow(key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Try again later.",
        )


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, database: DatabaseSession) -> UserRead:
    enforce_auth_rate_limit(request, str(payload.email))
    return AuthService(database).register(payload, get_client_ip(request))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, database: DatabaseSession) -> TokenResponse:
    enforce_auth_rate_limit(request, str(payload.email))
    return AuthService(database).login(payload, get_client_ip(request))


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: CurrentUser) -> UserRead:
    return current_user
