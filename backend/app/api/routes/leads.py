import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_db, require_roles
from app.models.lead import LeadStatus
from app.models.user import User, UserRole
from app.schemas.lead import LeadCreate, LeadListResponse, LeadRead, LeadUpdate
from app.schemas.outreach import (
    CallSummaryCreate,
    CallSummaryRead,
    FollowUpCreate,
    FollowUpRead,
    FollowUpUpdate,
    LeadQualificationRead,
    OutreachDraftCreate,
    OutreachDraftRead,
)
from app.services.lead_service import LeadService
from app.services.outreach_service import OutreachService

router = APIRouter(tags=["leads"])
DatabaseSession = Annotated[Session, Depends(get_db)]
LeadEditor = Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.SALES_AGENT))]
LeadReader = Annotated[
    User, Depends(require_roles(UserRole.ADMIN, UserRole.SALES_AGENT, UserRole.REVIEWER))
]


@router.post("/leads", response_model=LeadRead, status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreate, request: Request, database: DatabaseSession, actor: LeadEditor
) -> LeadRead:
    return LeadService(database).create_lead(payload, actor, get_client_ip(request))


@router.get("/leads", response_model=LeadListResponse)
def list_leads(
    database: DatabaseSession,
    actor: LeadReader,
    status_filter: Annotated[LeadStatus | None, Query(alias="status")] = None,
    industry: str | None = None,
    location: str | None = None,
    owner_id: uuid.UUID | None = None,
    search: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LeadListResponse:
    leads, total = LeadService(database).list_leads(
        status_filter=status_filter,
        industry=industry,
        location=location,
        owner_id=owner_id,
        search=search,
        limit=limit,
        offset=offset,
        actor=actor,
    )
    return LeadListResponse(items=leads, total=total, limit=limit, offset=offset)


@router.get("/leads/{lead_id}", response_model=LeadRead)
def get_lead(
    lead_id: uuid.UUID, request: Request, database: DatabaseSession, actor: LeadReader
) -> LeadRead:
    return LeadService(database).get_lead(lead_id, actor, get_client_ip(request))


@router.patch("/leads/{lead_id}", response_model=LeadRead)
def update_lead(
    lead_id: uuid.UUID,
    payload: LeadUpdate,
    request: Request,
    database: DatabaseSession,
    actor: LeadEditor,
) -> LeadRead:
    return LeadService(database).update_lead(lead_id, payload, actor, get_client_ip(request))


@router.delete("/leads/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(
    lead_id: uuid.UUID, request: Request, database: DatabaseSession, actor: LeadEditor
) -> Response:
    LeadService(database).delete_lead(lead_id, actor, get_client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/leads/{lead_id}/outreach/draft",
    response_model=OutreachDraftRead,
    status_code=status.HTTP_201_CREATED,
)
def create_outreach_draft(
    lead_id: uuid.UUID, payload: OutreachDraftCreate, database: DatabaseSession, actor: LeadEditor
) -> OutreachDraftRead:
    return OutreachService(database).create_draft(lead_id, payload, actor)


@router.post(
    "/leads/{lead_id}/followups", response_model=FollowUpRead, status_code=status.HTTP_201_CREATED
)
def create_follow_up(
    lead_id: uuid.UUID, payload: FollowUpCreate, database: DatabaseSession, actor: LeadEditor
) -> FollowUpRead:
    return OutreachService(database).create_follow_up(lead_id, payload, actor)


@router.get("/followups", response_model=list[FollowUpRead])
def list_follow_ups(database: DatabaseSession, actor: LeadReader) -> list[FollowUpRead]:
    return OutreachService(database).list_follow_ups(actor)


@router.patch("/followups/{task_id}", response_model=FollowUpRead)
def update_follow_up(
    task_id: uuid.UUID, payload: FollowUpUpdate, database: DatabaseSession, actor: LeadEditor
) -> FollowUpRead:
    return OutreachService(database).complete_follow_up(task_id, payload.status, actor)


@router.get("/leads/{lead_id}/outreach", response_model=list[OutreachDraftRead])
def lead_outreach(
    lead_id: uuid.UUID, database: DatabaseSession, actor: LeadReader
) -> list[OutreachDraftRead]:
    return OutreachService(database).lead_drafts(lead_id, actor)


@router.get("/leads/{lead_id}/qualifications", response_model=list[LeadQualificationRead])
def lead_qualifications(
    lead_id: uuid.UUID, database: DatabaseSession, actor: LeadReader
) -> list[LeadQualificationRead]:
    return OutreachService(database).lead_qualifications(lead_id, actor)


@router.get("/leads/{lead_id}/call-summaries", response_model=list[CallSummaryRead])
def lead_call_summaries(
    lead_id: uuid.UUID, database: DatabaseSession, actor: LeadReader
) -> list[CallSummaryRead]:
    return OutreachService(database).lead_call_summaries(lead_id, actor)


@router.post(
    "/leads/{lead_id}/call-summary",
    response_model=CallSummaryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_call_summary(
    lead_id: uuid.UUID, payload: CallSummaryCreate, database: DatabaseSession, actor: LeadEditor
) -> CallSummaryRead:
    return OutreachService(database).create_call_summary(lead_id, payload, actor)
