import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_roles
from app.models.user import User, UserRole
from app.schemas.outreach import OutreachDecision, OutreachDraftRead, OutreachQueueRequest
from app.services.outreach_service import OutreachService
from app.workers.tasks import send_approved_outreach

router = APIRouter(prefix="/outreach", tags=["outreach"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
Approver = Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.REVIEWER))]
QueueActor = Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.SALES_AGENT))]


@router.get("/pending", response_model=list[OutreachDraftRead])
def pending(database: DatabaseSession, _: Approver) -> list[OutreachDraftRead]:
    return OutreachService(database).pending()


@router.get("/{draft_id}", response_model=OutreachDraftRead)
def get_draft(
    draft_id: uuid.UUID, database: DatabaseSession, user: CurrentUser
) -> OutreachDraftRead:
    return OutreachService(database).get_draft(draft_id, user)


@router.post("/{draft_id}/approve", response_model=OutreachDraftRead)
def approve(
    draft_id: uuid.UUID, payload: OutreachDecision, database: DatabaseSession, user: Approver
) -> OutreachDraftRead:
    return OutreachService(database).approve(draft_id, user, payload.notes)


@router.post("/{draft_id}/reject", response_model=OutreachDraftRead)
def reject(
    draft_id: uuid.UUID, payload: OutreachDecision, database: DatabaseSession, user: Approver
) -> OutreachDraftRead:
    return OutreachService(database).reject(draft_id, user, payload.notes)


@router.post("/{draft_id}/queue", response_model=OutreachDraftRead)
def queue(
    draft_id: uuid.UUID, payload: OutreachQueueRequest, database: DatabaseSession, user: QueueActor
) -> OutreachDraftRead:
    draft = OutreachService(database).queue(draft_id, user, payload.idempotency_key)
    try:
        send_approved_outreach.delay(str(draft.id))
    except Exception:
        # The queued state is durable; a worker can pick it up after a transient broker outage.
        pass
    return draft
