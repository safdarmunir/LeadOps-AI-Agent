import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite+pysqlite://"
os.environ["JWT_SECRET_KEY"] = "test-only-not-for-production"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"

from app.api.deps import get_db
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.main import app
from app.models import AuditLog, Lead, User, UserRole  # noqa: F401


@pytest.fixture()
def database() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def client(database: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield database

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def user_factory(database: Session):
    def create_user(
        *,
        email: str,
        role: UserRole = UserRole.SALES_AGENT,
        password: str = "correct-horse-battery",
        is_active: bool = True,
    ) -> User:
        user = User(
            full_name=email.split("@", maxsplit=1)[0].replace(".", " ").title(),
            email=email,
            hashed_password=hash_password(password),
            role=role,
            is_active=is_active,
        )
        database.add(user)
        database.commit()
        database.refresh(user)
        return user

    return create_user


@pytest.fixture()
def admin_headers(user_factory) -> dict[str, str]:
    admin = user_factory(email="admin@example.com", role=UserRole.ADMIN)
    return {"Authorization": f"Bearer {create_access_token(admin.id)}"}
