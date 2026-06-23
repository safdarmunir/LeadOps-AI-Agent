import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.agent_records import OutreachDraftStatus


class OutreachDraftCreate(BaseModel):
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=8000)


class OutreachDecision(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)


class OutreachQueueRequest(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=255)


class OutreachDraftRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    lead_id: uuid.UUID
    channel: str
    subject: str
    body: str
    status: OutreachDraftStatus
    approval_notes: str | None
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    sent_at: datetime | None
    provider_message_id: str | None
    idempotency_key: str | None
    created_by: uuid.UUID | None
    created_at: datetime


class FollowUpCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2000)
    due_at: datetime | None = None
    assigned_to: uuid.UUID | None = None


class FollowUpRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    lead_id: uuid.UUID
    title: str
    description: str
    due_at: datetime | None
    status: str
    assigned_to: uuid.UUID | None
    created_by: uuid.UUID | None
    created_at: datetime


class FollowUpUpdate(BaseModel):
    status: Literal["open", "completed", "cancelled"]


class LeadQualificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lead_id: uuid.UUID
    score: int
    category: str
    reasoning: str
    recommended_next_step: str
    model_name: str
    created_by: uuid.UUID | None
    created_at: datetime


class CallSummaryCreate(BaseModel):
    call_date: datetime
    duration_seconds: int | None = Field(default=None, ge=0)
    transcript: str | None = None
    summary: str = Field(min_length=1, max_length=8000)
    objections: list[str] = Field(default_factory=list)
    sentiment: str | None = Field(default=None, max_length=50)
    next_step: str | None = Field(default=None, max_length=2000)


class CallSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    lead_id: uuid.UUID
    call_date: datetime
    duration_seconds: int | None
    summary: str
    objections: list[str] | None
    sentiment: str | None
    next_step: str | None
    created_by: uuid.UUID | None
    created_at: datetime
