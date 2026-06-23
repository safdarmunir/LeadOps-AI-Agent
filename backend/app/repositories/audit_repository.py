from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


class AuditRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def add(self, audit_log: AuditLog, *, commit: bool) -> AuditLog:
        self.database.add(audit_log)
        if commit:
            self.database.commit()
            self.database.refresh(audit_log)
        else:
            self.database.flush()
        return audit_log

    def list_recent(self, limit: int) -> list[AuditLog]:
        return list(
            self.database.scalars(
                select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
            )
        )
