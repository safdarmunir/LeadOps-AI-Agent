import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.lead import LeadStatus


class LeadCreate(BaseModel):
    company_name: str = Field(min_length=1, max_length=255)
    contact_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=50)
    website: str | None = Field(default=None, max_length=500)
    industry: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=160)
    employee_count: int | None = Field(default=None, ge=1)
    annual_revenue_range: str | None = Field(default=None, max_length=100)
    lead_source: str | None = Field(default=None, max_length=120)
    status: LeadStatus = LeadStatus.NEW
    owner_id: uuid.UUID | None = None
    notes: str | None = None
    is_do_not_contact: bool = False


class LeadUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=255)
    contact_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    website: str | None = Field(default=None, max_length=500)
    industry: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=160)
    employee_count: int | None = Field(default=None, ge=1)
    annual_revenue_range: str | None = Field(default=None, max_length=100)
    lead_source: str | None = Field(default=None, max_length=120)
    status: LeadStatus | None = None
    owner_id: uuid.UUID | None = None
    notes: str | None = None
    is_do_not_contact: bool | None = None


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_name: str
    contact_name: str
    email: EmailStr
    phone: str | None
    website: str | None
    industry: str | None
    location: str | None
    employee_count: int | None
    annual_revenue_range: str | None
    lead_source: str | None
    status: LeadStatus
    owner_id: uuid.UUID | None
    notes: str | None
    is_do_not_contact: bool
    created_at: datetime
    updated_at: datetime


class LeadListResponse(BaseModel):
    items: list[LeadRead]
    total: int
    limit: int
    offset: int
