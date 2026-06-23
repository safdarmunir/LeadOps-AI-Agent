import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.integrations.fake_email_provider import FakeEmailProvider
from app.models import UserRole


def make_lead(client: TestClient, headers: dict[str, str], email: str) -> str:
    response = client.post(
        "/leads",
        json={"company_name": "Test Billing", "contact_name": "Test", "email": email},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_approval_queue_and_fake_send(client: TestClient, admin_headers: dict[str, str]) -> None:
    lead_id = make_lead(client, admin_headers, "outreach@example.com")
    draft = client.post(
        f"/leads/{lead_id}/outreach/draft",
        json={"subject": "Hello", "body": "Draft only"},
        headers=admin_headers,
    )
    assert draft.status_code == 201
    draft_id = draft.json()["id"]
    assert draft.json()["status"] == "pending_approval"
    assert (
        client.post(
            f"/outreach/{draft_id}/queue",
            json={"idempotency_key": "abcdefgh"},
            headers=admin_headers,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/outreach/{draft_id}/approve", json={"notes": "ok"}, headers=admin_headers
        ).status_code
        == 200
    )
    queued = client.post(
        f"/outreach/{draft_id}/queue", json={"idempotency_key": "abcdefgh"}, headers=admin_headers
    )
    assert queued.status_code == 200


def test_dnc_blocks_draft(client: TestClient, admin_headers: dict[str, str]) -> None:
    lead_id = make_lead(client, admin_headers, "dnc@example.com")
    assert (
        client.patch(
            f"/leads/{lead_id}", json={"is_do_not_contact": True}, headers=admin_headers
        ).status_code
        == 200
    )
    response = client.post(
        f"/leads/{lead_id}/outreach/draft",
        json={"subject": "No", "body": "Blocked"},
        headers=admin_headers,
    )
    assert response.status_code == 403


def test_sales_agent_cannot_access_another_agents_draft(
    client: TestClient, admin_headers: dict[str, str], user_factory
) -> None:
    lead_id = make_lead(client, admin_headers, "private-draft@example.com")
    draft = client.post(
        f"/leads/{lead_id}/outreach/draft",
        json={"subject": "Private", "body": "Not for another agent"},
        headers=admin_headers,
    )
    sales_agent = user_factory(email="sales@example.com", role=UserRole.SALES_AGENT)
    sales_headers = {"Authorization": f"Bearer {create_access_token(sales_agent.id)}"}
    assert client.get(f"/outreach/{draft.json()['id']}", headers=sales_headers).status_code == 403


def test_reviewer_cannot_queue_approved_outreach(
    client: TestClient, admin_headers: dict[str, str], user_factory
) -> None:
    lead_id = make_lead(client, admin_headers, "approval-boundary@example.com")
    draft = client.post(
        f"/leads/{lead_id}/outreach/draft",
        json={"subject": "Approval boundary", "body": "Reviewer cannot queue."},
        headers=admin_headers,
    )
    draft_id = draft.json()["id"]
    assert (
        client.post(f"/outreach/{draft_id}/approve", json={}, headers=admin_headers).status_code
        == 200
    )
    reviewer = user_factory(email="reviewer@example.com", role=UserRole.REVIEWER)
    reviewer_headers = {"Authorization": f"Bearer {create_access_token(reviewer.id)}"}
    response = client.post(
        f"/outreach/{draft_id}/queue",
        json={"idempotency_key": "reviewer-cannot-queue"},
        headers=reviewer_headers,
    )
    assert response.status_code == 403


def test_fake_provider_failure_is_simulated_without_email_delivery() -> None:
    with pytest.raises(RuntimeError, match="failure simulation"):
        FakeEmailProvider(simulate_failure=True).send(
            recipient="test@example.com", subject="No send", body="Synthetic", dry_run=True
        )


def test_lead_activity_follow_up_completion_and_admin_audit_feed(
    client: TestClient, admin_headers: dict[str, str], user_factory
) -> None:
    lead_id = make_lead(client, admin_headers, "frontend-support@example.com")
    follow_up = client.post(
        f"/leads/{lead_id}/followups",
        json={"title": "Frontend task", "description": "Complete this task."},
        headers=admin_headers,
    )
    assert follow_up.status_code == 201
    completed = client.patch(
        f"/followups/{follow_up.json()['id']}",
        json={"status": "completed"},
        headers=admin_headers,
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert (
        client.patch(
            f"/followups/{follow_up.json()['id']}",
            json={"status": "unbounded-state"},
            headers=admin_headers,
        ).status_code
        == 422
    )
    for suffix in ("outreach", "qualifications", "call-summaries"):
        assert client.get(f"/leads/{lead_id}/{suffix}", headers=admin_headers).status_code == 200
    assert client.get("/audit-logs", headers=admin_headers).status_code == 200
    actions = {event["action"] for event in client.get("/audit-logs", headers=admin_headers).json()}
    assert "followup.status_updated" in actions
    sales_agent = user_factory(email="audit-sales@example.com", role=UserRole.SALES_AGENT)
    sales_headers = {"Authorization": f"Bearer {create_access_token(sales_agent.id)}"}
    assert client.get("/audit-logs", headers=sales_headers).status_code == 403
