import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.n8n_client import N8nWebhookClient
from app.models import (
    CallSummary,
    FollowUpTask,
    Lead,
    LeadQualification,
    OutreachDraft,
    OutreachDraftStatus,
    User,
)
from app.repositories.agent_repository import AgentRepository
from app.schemas.outreach import CallSummaryCreate, FollowUpCreate, OutreachDraftCreate
from app.services.audit_service import AuditService
from app.services.lead_service import LeadService


class OutreachService:
    def __init__(self, database: Session) -> None:
        self.database = database
        self.repository = AgentRepository(database)
        self.audit = AuditService(database)
        self.webhooks = N8nWebhookClient()

    def create_draft(
        self, lead_id: uuid.UUID, payload: OutreachDraftCreate, actor: User
    ) -> OutreachDraft:
        lead = LeadService(self.database).get_lead(lead_id, actor)
        self._ensure_contactable(lead)
        draft = self.repository.add_outreach_draft(
            OutreachDraft(
                lead_id=lead.id,
                channel="email",
                subject=payload.subject,
                body=payload.body,
                status=OutreachDraftStatus.PENDING_APPROVAL,
                created_by=actor.id,
            )
        )
        self.audit.log(
            user_id=actor.id,
            action="outreach.draft_created",
            entity_type="outreach_draft",
            entity_id=draft.id,
            commit=True,
        )
        return draft

    def get_draft(self, draft_id: uuid.UUID, actor: User | None = None) -> OutreachDraft:
        draft = self.repository.get_draft(draft_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Outreach draft not found.")
        if actor:
            LeadService(self.database).get_lead(draft.lead_id, actor)
        return draft

    def pending(self) -> list[OutreachDraft]:
        return self.repository.list_pending_approvals()

    def approve(self, draft_id: uuid.UUID, actor: User, notes: str | None) -> OutreachDraft:
        draft = self._transition(
            draft_id, {OutreachDraftStatus.PENDING_APPROVAL}, OutreachDraftStatus.APPROVED
        )
        draft.approved_by, draft.approved_at, draft.approval_notes = (
            actor.id,
            datetime.now(UTC),
            notes,
        )
        self.repository.add_outreach_draft(draft)
        self.audit.log(
            user_id=actor.id,
            action="outreach.approved",
            entity_type="outreach_draft",
            entity_id=draft.id,
            commit=True,
        )
        self.webhooks.emit(
            "outreach_approved", {"draft_id": str(draft.id), "lead_id": str(draft.lead_id)}
        )
        return draft

    def reject(self, draft_id: uuid.UUID, actor: User, notes: str | None) -> OutreachDraft:
        draft = self._transition(
            draft_id, {OutreachDraftStatus.PENDING_APPROVAL}, OutreachDraftStatus.REJECTED
        )
        draft.approval_notes = notes
        self.repository.add_outreach_draft(draft)
        self.audit.log(
            user_id=actor.id,
            action="outreach.rejected",
            entity_type="outreach_draft",
            entity_id=draft.id,
            commit=True,
        )
        return draft

    def queue(self, draft_id: uuid.UUID, actor: User, idempotency_key: str) -> OutreachDraft:
        draft = self.get_draft(draft_id, actor)
        if draft.status != OutreachDraftStatus.APPROVED:
            raise HTTPException(
                status_code=409,
                detail=f"Draft cannot transition from {draft.status.value} to queued.",
            )
        lead = LeadService(self.database).get_lead(draft.lead_id, actor)
        self._ensure_contactable(lead)
        if self.database.scalar(
            select(OutreachDraft).where(OutreachDraft.idempotency_key == idempotency_key)
        ):
            raise HTTPException(status_code=409, detail="Idempotency key was already used.")
        self._enforce_rate_limits(actor.id, lead.id)
        draft.status = OutreachDraftStatus.QUEUED
        draft.idempotency_key = idempotency_key
        self.repository.add_outreach_draft(draft)
        self.audit.log(
            user_id=actor.id,
            action="outreach.queued",
            entity_type="outreach_draft",
            entity_id=draft.id,
            commit=True,
        )
        return draft

    def create_follow_up(
        self, lead_id: uuid.UUID, payload: FollowUpCreate, actor: User
    ) -> FollowUpTask:
        LeadService(self.database).get_lead(lead_id, actor)
        task = self.repository.add_follow_up_task(
            FollowUpTask(
                lead_id=lead_id,
                title=payload.title,
                description=payload.description,
                due_at=payload.due_at,
                assigned_to=payload.assigned_to or actor.id,
                created_by=actor.id,
            )
        )
        self.audit.log(
            user_id=actor.id,
            action="followup.created",
            entity_type="follow_up_task",
            entity_id=task.id,
            commit=True,
        )
        self.webhooks.emit("followup_created", {"task_id": str(task.id), "lead_id": str(lead_id)})
        return task

    def list_follow_ups(self, actor: User) -> list[FollowUpTask]:
        owner_id = actor.id if actor.role.value == "sales_agent" else None
        return self.repository.list_follow_ups(owner_id)

    def complete_follow_up(self, task_id: uuid.UUID, status: str, actor: User) -> FollowUpTask:
        task = self.repository.get_follow_up(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Follow-up task not found.")
        LeadService(self.database).get_lead(task.lead_id, actor)
        task.status = status
        updated = self.repository.add_follow_up_task(task)
        self.audit.log(
            user_id=actor.id,
            action="followup.status_updated",
            entity_type="follow_up_task",
            entity_id=updated.id,
            metadata={"status": updated.status},
            commit=True,
        )
        return updated

    def lead_drafts(self, lead_id: uuid.UUID, actor: User) -> list[OutreachDraft]:
        LeadService(self.database).get_lead(lead_id, actor)
        return self.repository.list_drafts_for_lead(lead_id)

    def lead_qualifications(self, lead_id: uuid.UUID, actor: User) -> list[LeadQualification]:
        LeadService(self.database).get_lead(lead_id, actor)
        return self.repository.list_qualifications_for_lead(lead_id)

    def lead_call_summaries(self, lead_id: uuid.UUID, actor: User) -> list[CallSummary]:
        LeadService(self.database).get_lead(lead_id, actor)
        return self.repository.list_call_summaries_for_lead(lead_id)

    def create_call_summary(
        self, lead_id: uuid.UUID, payload: CallSummaryCreate, actor: User
    ) -> CallSummary:
        LeadService(self.database).get_lead(lead_id, actor)
        summary = self.repository.add_call_summary(
            CallSummary(lead_id=lead_id, created_by=actor.id, **payload.model_dump())
        )
        self.audit.log(
            user_id=actor.id,
            action="call_summary.created",
            entity_type="call_summary",
            entity_id=summary.id,
            commit=True,
        )
        return summary

    def _transition(
        self, draft_id: uuid.UUID, allowed: set[OutreachDraftStatus], target: OutreachDraftStatus
    ) -> OutreachDraft:
        draft = self.get_draft(draft_id)
        if draft.status not in allowed:
            raise HTTPException(
                status_code=409,
                detail=f"Draft cannot transition from {draft.status.value} to {target.value}.",
            )
        draft.status = target
        return draft

    @staticmethod
    def _ensure_contactable(lead: Lead) -> None:
        if lead.is_do_not_contact or lead.status.value == "do_not_contact":
            raise HTTPException(
                status_code=403, detail="Do-not-contact enforcement blocked outreach."
            )

    def _enforce_rate_limits(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> None:
        settings = get_settings()
        start_of_day = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        sent_today = self.database.scalars(
            select(OutreachDraft).where(
                OutreachDraft.status.in_([OutreachDraftStatus.QUEUED, OutreachDraftStatus.SENT]),
                OutreachDraft.created_at >= start_of_day,
            )
        ).all()
        user_count = sum(1 for draft in sent_today if draft.created_by == user_id)
        lead_count = sum(1 for draft in sent_today if draft.lead_id == lead_id)
        if (
            user_count >= settings.outreach_daily_limit
            or lead_count >= settings.outreach_per_lead_limit
        ):
            raise HTTPException(status_code=429, detail="Outreach rate limit exceeded.")
