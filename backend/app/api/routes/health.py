from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text

from app.db.session import SessionLocal

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadinessResponse(HealthResponse):
    database: str


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return process health without exposing infrastructure details."""
    return HealthResponse(status="ok", service="leadops-api")


@router.get("/ready", response_model=ReadinessResponse)
def readiness_check() -> ReadinessResponse:
    """Confirm the API can obtain a database connection without leaking error details."""
    try:
        with SessionLocal() as database:
            database.execute(text("SELECT 1"))
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service dependencies are not ready.",
        ) from error
    return ReadinessResponse(status="ok", service="leadops-api", database="ok")
