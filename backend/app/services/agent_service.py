from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.agents.graph import run_agent_graph
from app.agents.policies import QUALIFY_LEAD, allowed_tools_for_role
from app.agents.state import AgentState
from app.agents.tools.controlled_tools import ControlledToolService, ToolContext, ToolPolicyError
from app.models.user import User
from app.schemas.agent import AgentChatRequest, AgentChatResponse, LeadQualificationResult


class AgentService:
    def __init__(self, database: Session, user: User, ip_address: str | None) -> None:
        self.user = user
        self.tool_service = ControlledToolService(
            ToolContext(database=database, user=user, ip_address=ip_address)
        )

    def chat(self, payload: AgentChatRequest, ip_address: str | None) -> AgentChatResponse:
        state: AgentState = {
            "user_id": str(self.user.id),
            "role": self.user.role.value,
            "user_query": payload.user_query,
            "lead_id": str(payload.lead_id) if payload.lead_id else None,
            "messages": payload.messages,
            "allowed_tools": allowed_tools_for_role(self.user.role),
            "tool_results": [],
            "pending_approval_required": False,
            "final_response": "",
            "request_ip": ip_address,
        }
        try:
            final_state = run_agent_graph(state, self.tool_service)
        except ToolPolicyError as error:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from None
        except (ValueError, PermissionError) as error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(error),
            ) from None
        return AgentChatResponse(
            final_response=final_state["final_response"],
            tool_results=final_state["tool_results"],
            pending_approval_required=final_state["pending_approval_required"],
            allowed_tools=final_state["allowed_tools"],
            fallback_used=final_state.get("fallback_used", False),
        )

    def qualify_lead(self, lead_id: str) -> LeadQualificationResult:
        try:
            result = self.tool_service.execute(QUALIFY_LEAD, {"lead_id": lead_id})
        except ToolPolicyError as error:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from None
        return LeadQualificationResult.model_validate(result)
