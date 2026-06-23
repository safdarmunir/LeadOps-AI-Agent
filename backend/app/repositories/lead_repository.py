import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.lead import Lead, LeadStatus


class LeadRepository:
    """Database operations for leads; business rules live in LeadService."""

    def __init__(self, database: Session) -> None:
        self.database = database

    def create(self, lead: Lead) -> Lead:
        self.database.add(lead)
        self.database.commit()
        self.database.refresh(lead)
        return lead

    def get(self, lead_id: uuid.UUID) -> Lead | None:
        return self.database.get(Lead, lead_id)

    def list_leads(
        self,
        *,
        status: LeadStatus | None,
        industry: str | None,
        location: str | None,
        owner_id: uuid.UUID | None,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Lead], int]:
        filters = self._filters(status, industry, location, owner_id, search)
        statement = select(Lead).where(*filters).order_by(Lead.created_at.desc())
        total = self.database.scalar(select(func.count()).select_from(Lead).where(*filters)) or 0
        leads = list(self.database.scalars(statement.offset(offset).limit(limit)))
        return leads, total

    def update(self, lead: Lead) -> Lead:
        self.database.add(lead)
        self.database.commit()
        self.database.refresh(lead)
        return lead

    def delete(self, lead: Lead) -> None:
        self.database.delete(lead)
        self.database.commit()

    @staticmethod
    def _filters(
        status: LeadStatus | None,
        industry: str | None,
        location: str | None,
        owner_id: uuid.UUID | None,
        search: str | None,
    ) -> list[object]:
        filters: list[object] = []
        if status is not None:
            filters.append(Lead.status == status)
        if industry:
            filters.append(Lead.industry.ilike(f"%{industry.strip()}%"))
        if location:
            filters.append(Lead.location.ilike(f"%{location.strip()}%"))
        if owner_id is not None:
            filters.append(Lead.owner_id == owner_id)
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Lead.company_name.ilike(term),
                    Lead.contact_name.ilike(term),
                    Lead.email.ilike(term),
                )
            )
        return filters
