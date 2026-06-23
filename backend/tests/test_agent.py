import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.llm.client import MockLLMClient
from app.models import OutreachDraft, ToolExecutionLog, UserRole
from app.schemas.agent import LeadQualificationResult


def authorization(user_id) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def create_lead(client: TestClient, headers: dict[str, str], email: str) -> dict[str, object]:
    response = client.post(
        "/leads",
        json={
            "company_name": "Synthetic Revenue Cycle Group",
            "contact_name": "Agent Test Contact",
            "email": email,
            "industry": "Medical Billing / RCM",
            "location": "Austin, TX",
            "employee_count": 75,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


def test_role_based_tool_access(
    client: TestClient, user_factory, admin_headers: dict[str, str], database: Session
) -> None:
    reviewer = user_factory(email="agent.reviewer@example.com", role=UserRole.REVIEWER)
    lead = create_lead(client, admin_headers, "reviewer-lead@example.com")

    response = client.post(
        "/agent/chat",
        json={"user_query": "qualify this lead", "lead_id": lead["id"]},
        headers=authorization(reviewer.id),
    )

    assert response.status_code == 403
    blocked_log = database.scalar(
        select(ToolExecutionLog).where(
            ToolExecutionLog.tool_name == "qualify_lead", ToolExecutionLog.status == "blocked"
        )
    )
    assert blocked_log is not None


def test_agent_cannot_send_outreach(
    client: TestClient, admin_headers: dict[str, str], database: Session
) -> None:
    lead = create_lead(client, admin_headers, "send-lead@example.com")

    response = client.post(
        "/agent/chat",
        json={"user_query": "send an email to this lead", "lead_id": lead["id"]},
        headers=admin_headers,
    )

    assert response.status_code == 403
    assert database.scalar(select(OutreachDraft)) is None
    assert (
        database.scalar(
            select(ToolExecutionLog).where(
                ToolExecutionLog.tool_name == "send_email", ToolExecutionLog.status == "blocked"
            )
        )
        is not None
    )


def test_agent_creates_pending_approval_draft_and_logs_tool(
    client: TestClient, admin_headers: dict[str, str], database: Session
) -> None:
    lead = create_lead(client, admin_headers, "draft-lead@example.com")

    response = client.post(
        "/agent/chat",
        json={"user_query": "draft outreach for this lead", "lead_id": lead["id"]},
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["pending_approval_required"] is True
    assert body["tool_results"][0]["status"] == "pending_approval"
    draft = database.scalar(select(OutreachDraft))
    assert draft is not None
    assert draft.status.value == "pending_approval"
    assert (
        database.scalar(
            select(ToolExecutionLog).where(ToolExecutionLog.tool_name == "create_outreach_draft")
        )
        is not None
    )


def test_qualification_endpoint_returns_strict_result(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    lead = create_lead(client, admin_headers, "qualified-lead@example.com")

    response = client.post(f"/leads/{lead['id']}/qualify", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["lead_id"] == lead["id"]
    assert response.json()["fallback_used"] is True


def test_structured_output_validation_and_mock_llm_behavior() -> None:
    with pytest.raises(ValidationError):
        LeadQualificationResult.model_validate(
            {
                "lead_id": "b3a181f6-a8cb-42a8-bc6b-a7bb3c1f9614",
                "score": 101,
                "category": "high",
                "reasoning": "Invalid score.",
                "recommended_next_step": "Do nothing.",
                "model_name": "bad",
                "unexpected": "rejected",
            }
        )

    result = MockLLMClient().generate(
        LeadQualificationResult,
        {
            "lead_id": "b3a181f6-a8cb-42a8-bc6b-a7bb3c1f9614",
            "lead": {"company_name": "Mock Co", "employee_count": 75},
        },
    )
    assert result.score == 82
    assert result.fallback_used is True
