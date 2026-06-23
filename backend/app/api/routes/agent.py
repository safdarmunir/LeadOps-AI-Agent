from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.user import User, UserRole
from app.schemas.agent import AgentChatRequest, AgentChatResponse, LeadQualificationResult
from app.services.agent_service import AgentService

router = APIRouter(tags=["agent"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
LeadQualifier = Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.SALES_AGENT))]


@router.post("/agent/chat", response_model=AgentChatResponse)
def chat_with_agent(
    payload: AgentChatRequest,
    request: Request,
    database: DatabaseSession,
    user: CurrentUser,
) -> AgentChatResponse:
    client_ip = get_client_ip(request)
    return AgentService(database, user, client_ip).chat(payload, client_ip)


@router.post("/leads/{lead_id}/qualify", response_model=LeadQualificationResult)
def qualify_lead(
    lead_id: str,
    request: Request,
    database: DatabaseSession,
    user: LeadQualifier,
) -> LeadQualificationResult:
    return AgentService(database, user, get_client_ip(request)).qualify_lead(lead_id)
