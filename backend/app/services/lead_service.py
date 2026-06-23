import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.lead import Lead, LeadStatus
from app.models.user import User, UserRole
from app.repositories.lead_repository import LeadRepository
from app.schemas.lead import LeadCreate, LeadUpdate
from app.services.audit_service import AuditService


class LeadService:
    """Lead use cases and API-safe error handling."""

    def __init__(self, database: Session) -> None:
        self.repository = LeadRepository(database)
        self.audit = AuditService(database)

    def create_lead(self, payload: LeadCreate, actor: User, ip_address: str | None) -> Lead:
        values = payload.model_dump()
        if actor.role == UserRole.SALES_AGENT:
            values["owner_id"] = actor.id
        lead = self.repository.create(Lead(**values))
        self.audit.log(
            user_id=actor.id,
            action="lead.created",
            entity_type="lead",
            entity_id=lead.id,
            metadata={"owner_id": str(lead.owner_id) if lead.owner_id else None},
            ip_address=ip_address,
            commit=True,
        )
        return lead

    def get_lead(
        self,
        lead_id: uuid.UUID,
        actor: User | None = None,
        ip_address: str | None = None,
    ) -> Lead:
        lead = self.repository.get(lead_id)
        if lead is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
        if actor and actor.role == UserRole.SALES_AGENT and lead.owner_id != actor.id:
            self._deny(actor, "lead.read", lead_id, ip_address)
        return lead

    def list_leads(
        self,
        *,
        status_filter: LeadStatus | None,
        industry: str | None,
        location: str | None,
        owner_id: uuid.UUID | None,
        search: str | None,
        limit: int,
        offset: int,
        actor: User,
    ) -> tuple[list[Lead], int]:
        if actor.role == UserRole.SALES_AGENT:
            owner_id = actor.id
        return self.repository.list_leads(
            status=status_filter,
            industry=industry,
            location=location,
            owner_id=owner_id,
            search=search,
            limit=limit,
            offset=offset,
        )

    def update_lead(
        self,
        lead_id: uuid.UUID,
        payload: LeadUpdate,
        actor: User,
        ip_address: str | None,
    ) -> Lead:
        lead = self.get_lead(lead_id, actor, ip_address)
        values = payload.model_dump(exclude_unset=True)
        if (
            actor.role == UserRole.SALES_AGENT
            and "owner_id" in values
            and values["owner_id"] != actor.id
        ):
            self._deny(actor, "lead.update", lead_id, ip_address)
        for field_name, value in values.items():
            setattr(lead, field_name, value)
        updated = self.repository.update(lead)
        self.audit.log(
            user_id=actor.id,
            action="lead.updated",
            entity_type="lead",
            entity_id=lead.id,
            metadata={"fields": sorted(values)},
            ip_address=ip_address,
            commit=True,
        )
        return updated

    def delete_lead(self, lead_id: uuid.UUID, actor: User, ip_address: str | None) -> None:
        lead = self.get_lead(lead_id, actor, ip_address)
        self.repository.delete(lead)
        self.audit.log(
            user_id=actor.id,
            action="lead.deleted",
            entity_type="lead",
            entity_id=lead_id,
            ip_address=ip_address,
            commit=True,
        )

    def _deny(self, actor: User, action: str, lead_id: uuid.UUID, ip_address: str | None) -> None:
        self.audit.log(
            user_id=actor.id,
            action="access_denied",
            entity_type="lead",
            entity_id=lead_id,
            metadata={"attempted_action": action},
            ip_address=ip_address,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot access this lead.",
        )
