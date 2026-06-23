import os

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole


def bootstrap_admin() -> None:
    """Create the initial administrator from explicit environment variables."""
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL")
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
    full_name = os.getenv("BOOTSTRAP_ADMIN_FULL_NAME", "LeadOps Administrator")
    if not email or not password:
        raise SystemExit("Set BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD before running.")
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise SystemExit("BOOTSTRAP_ADMIN_PASSWORD must be 12-72 bytes long.")
    with SessionLocal() as database:
        existing_user = database.scalar(select(User).where(User.email == email.lower()))
        if existing_user:
            print("Administrator already exists; no changes made.")
            return
        database.add(
            User(
                full_name=full_name,
                email=email.lower(),
                hashed_password=hash_password(password),
                role=UserRole.ADMIN,
            )
        )
        database.commit()
    print("Administrator created.")


if __name__ == "__main__":
    bootstrap_admin()
