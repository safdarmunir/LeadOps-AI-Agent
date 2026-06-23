from app.db.base import Base
from app.db.session import engine
from app.models import Lead, User  # noqa: F401


def create_schema_for_local_development() -> None:
    """Create tables for temporary local experiments; production uses Alembic."""
    Base.metadata.create_all(bind=engine)
