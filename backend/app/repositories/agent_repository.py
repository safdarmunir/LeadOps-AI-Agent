import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_records import (
    CallSummary,
    FollowUpTask,
    LeadQualification,
    OutreachDraft,
    ToolExecutionLog,
)
from app.models.lead import Lead


class AgentRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def add_qualification(self, result: LeadQualification) -> LeadQualification:
        return self._save(result)

    def add_outreach_draft(self, draft: OutreachDraft) -> OutreachDraft:
        return self._save(draft)

    def add_follow_up_task(self, task: FollowUpTask) -> FollowUpTask:
        return self._save(task)

    def add_call_summary(self, summary: CallSummary) -> CallSummary:
        return self._save(summary)

    def get_draft(self, draft_id: uuid.UUID) -> OutreachDraft | None:
        return self.database.get(OutreachDraft, draft_id)

    def list_drafts_for_lead(self, lead_id: uuid.UUID) -> list[OutreachDraft]:
        return list(
            self.database.scalars(
                select(OutreachDraft)
                .where(OutreachDraft.lead_id == lead_id)
                .order_by(OutreachDraft.created_at.desc())
            )
        )

    def list_qualifications_for_lead(self, lead_id: uuid.UUID) -> list[LeadQualification]:
        return list(
            self.database.scalars(
                select(LeadQualification)
                .where(LeadQualification.lead_id == lead_id)
                .order_by(LeadQualification.created_at.desc())
            )
        )

    def list_call_summaries_for_lead(self, lead_id: uuid.UUID) -> list[CallSummary]:
        return list(
            self.database.scalars(
                select(CallSummary)
                .where(CallSummary.lead_id == lead_id)
                .order_by(CallSummary.call_date.desc())
            )
        )

    def list_follow_ups(self, owner_id: uuid.UUID | None = None) -> list[FollowUpTask]:
        statement = select(FollowUpTask).order_by(FollowUpTask.due_at)
        if owner_id:
            statement = statement.join(Lead).where(Lead.owner_id == owner_id)
        return list(self.database.scalars(statement))

    def get_follow_up(self, task_id: uuid.UUID) -> FollowUpTask | None:
        return self.database.get(FollowUpTask, task_id)

    def add_tool_execution(self, log: ToolExecutionLog) -> ToolExecutionLog:
        return self._save(log)

    def list_pending_approvals(self) -> list[OutreachDraft]:
        return list(
            self.database.scalars(
                select(OutreachDraft)
                .where(OutreachDraft.status == "pending_approval")
                .order_by(OutreachDraft.created_at.desc())
            )
        )

    def _save(self, record):
        self.database.add(record)
        self.database.commit()
        self.database.refresh(record)
        return record
