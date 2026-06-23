import time
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.agents.policies import (
    CREATE_FOLLOW_UP_TASK,
    CREATE_OUTREACH_DRAFT,
    GET_LEAD_DETAILS,
    LIST_PENDING_APPROVALS,
    QUALIFY_LEAD,
    SEARCH_KNOWLEDGE_BASE,
    SEARCH_LEADS,
    is_tool_allowed,
)
from app.integrations.n8n_client import N8nWebhookClient
from app.llm.client import LLMUnavailableError, MockLLMClient, get_llm_client
from app.models import (
    FollowUpTask,
    LeadQualification,
    OutreachDraft,
    OutreachDraftStatus,
    ToolExecutionLog,
    User,
)
from app.repositories.agent_repository import AgentRepository
from app.schemas.agent import FollowUpSuggestionResult, LeadQualificationResult, OutreachDraftResult
from app.schemas.knowledge import KnowledgeSearchRequest
from app.services.knowledge_service import KnowledgeService
from app.services.lead_service import LeadService


class ToolPolicyError(PermissionError):
    pass


@dataclass(frozen=True)
class ToolContext:
    database: Session
    user: User
    ip_address: str | None


class ControlledToolService:
    """Executes only approved server-side tools and records every execution."""

    def __init__(self, context: ToolContext) -> None:
        self.context = context
        self.repository = AgentRepository(context.database)
        self.leads = LeadService(context.database)
        self.knowledge = KnowledgeService(context.database)

    def execute(self, tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        started = time.perf_counter()
        if not is_tool_allowed(self.context.user.role, tool_name):
            self._log(
                tool_name,
                tool_input,
                {"error": "Tool is not permitted."},
                "blocked",
                started,
            )
            raise ToolPolicyError("Tool is not permitted for this role or policy.")
        try:
            handlers = {
                SEARCH_LEADS: self.search_leads,
                GET_LEAD_DETAILS: self.get_lead_details,
                QUALIFY_LEAD: self.qualify_lead,
                CREATE_OUTREACH_DRAFT: self.create_outreach_draft,
                CREATE_FOLLOW_UP_TASK: self.create_follow_up_task,
                LIST_PENDING_APPROVALS: self.list_pending_approvals,
                SEARCH_KNOWLEDGE_BASE: self.search_knowledge_base,
            }
            result = handlers[tool_name](tool_input)
        except Exception as error:
            self._log(tool_name, tool_input, {"error": str(error)}, "failed", started)
            raise
        self._log(tool_name, tool_input, result, "success", started)
        return result

    def search_leads(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        leads, total = self.leads.list_leads(
            status_filter=None,
            industry=None,
            location=None,
            owner_id=None,
            search=str(tool_input.get("search", "")),
            limit=min(int(tool_input.get("limit", 10)), 25),
            offset=0,
            actor=self.context.user,
        )
        return {
            "total": total,
            "items": [
                {
                    "id": str(lead.id),
                    "company_name": lead.company_name,
                    "contact_name": lead.contact_name,
                }
                for lead in leads
            ],
        }

    def get_lead_details(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        lead = self._lead(tool_input)
        return self._lead_context(lead)

    def qualify_lead(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        lead = self._lead(tool_input)
        result = self._generate(LeadQualificationResult, lead)
        self.repository.add_qualification(
            LeadQualification(
                lead_id=lead.id,
                score=result.score,
                category=result.category,
                reasoning=result.reasoning,
                recommended_next_step=result.recommended_next_step,
                model_name=result.model_name,
                created_by=self.context.user.id,
            )
        )
        N8nWebhookClient().emit(
            "lead_qualified",
            {"lead_id": str(lead.id), "score": result.score, "category": result.category},
        )
        return result.model_dump(mode="json")

    def create_outreach_draft(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        lead = self._lead(tool_input)
        result = self._generate(OutreachDraftResult, lead)
        draft = self.repository.add_outreach_draft(
            OutreachDraft(
                lead_id=lead.id,
                channel=result.channel,
                subject=result.subject,
                body=result.body,
                status=OutreachDraftStatus.PENDING_APPROVAL,
                created_by=self.context.user.id,
            )
        )
        response = result.model_dump(mode="json")
        response["draft_id"] = str(draft.id)
        response["status"] = OutreachDraftStatus.PENDING_APPROVAL.value
        return response

    def create_follow_up_task(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        lead = self._lead(tool_input)
        result = self._generate(FollowUpSuggestionResult, lead)
        task = self.repository.add_follow_up_task(
            FollowUpTask(
                lead_id=lead.id,
                title=result.title,
                description=result.description,
                due_at=result.due_at,
                assigned_to=self.context.user.id,
                created_by=self.context.user.id,
            )
        )
        response = result.model_dump(mode="json")
        response["task_id"] = str(task.id)
        return response

    def list_pending_approvals(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        drafts = self.repository.list_pending_approvals()
        return {
            "total": len(drafts),
            "items": [
                {
                    "draft_id": str(draft.id),
                    "lead_id": str(draft.lead_id),
                    "subject": draft.subject,
                    "status": draft.status.value,
                }
                for draft in drafts
            ],
        }

    def search_knowledge_base(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        result = self.knowledge.search(
            KnowledgeSearchRequest(query=str(tool_input.get("query", "")), top_k=5)
        )
        return result.model_dump(mode="json")

    def _generate(self, schema, lead) -> Any:
        context = {"lead_id": str(lead.id), "lead": self._lead_context(lead)}
        try:
            return get_llm_client().generate(schema, context)
        except LLMUnavailableError:
            return MockLLMClient().generate(schema, context)

    def _lead(self, tool_input: dict[str, Any]):
        lead_id = tool_input.get("lead_id")
        if not lead_id:
            raise ValueError("lead_id is required for this tool.")
        return self.leads.get_lead(
            uuid.UUID(str(lead_id)), self.context.user, self.context.ip_address
        )

    @staticmethod
    def _lead_context(lead) -> dict[str, Any]:
        return {
            "id": str(lead.id),
            "company_name": lead.company_name,
            "contact_name": lead.contact_name,
            "email": lead.email,
            "industry": lead.industry,
            "location": lead.location,
            "employee_count": lead.employee_count,
            "lead_source": lead.lead_source,
        }

    def _log(
        self,
        tool_name: str,
        tool_input: dict[str, Any],
        tool_output: dict[str, Any],
        status: str,
        started: float,
    ) -> None:
        self.repository.add_tool_execution(
            ToolExecutionLog(
                user_id=self.context.user.id,
                tool_name=tool_name,
                tool_input_json=tool_input,
                tool_output_json=tool_output,
                status=status,
                execution_time_ms=round((time.perf_counter() - started) * 1000),
            )
        )
