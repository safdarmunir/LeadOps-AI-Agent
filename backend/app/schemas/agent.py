import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class LeadQualificationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lead_id: uuid.UUID
    score: int = Field(ge=0, le=100)
    category: Literal["high", "medium", "low"]
    reasoning: str = Field(min_length=1, max_length=2000)
    recommended_next_step: str = Field(min_length=1, max_length=1000)
    model_name: str
    fallback_used: bool = False


class OutreachDraftResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lead_id: uuid.UUID
    channel: Literal["email"] = "email"
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=8000)
    status: Literal["pending_approval"] = "pending_approval"
    model_name: str
    fallback_used: bool = False


class CallSummaryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=4000)
    objections: list[str]
    sentiment: Literal["positive", "neutral", "negative"]
    next_step: str = Field(min_length=1, max_length=1000)
    model_name: str
    fallback_used: bool = False


class FollowUpSuggestionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lead_id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2000)
    due_at: datetime | None = None
    model_name: str
    fallback_used: bool = False


class AgentChatRequest(BaseModel):
    user_query: str = Field(min_length=1, max_length=4000)
    lead_id: uuid.UUID | None = None
    messages: list[dict[str, str]] = Field(default_factory=list)


class AgentChatResponse(BaseModel):
    final_response: str
    tool_results: list[dict[str, Any]]
    pending_approval_required: bool
    allowed_tools: list[str]
    fallback_used: bool
