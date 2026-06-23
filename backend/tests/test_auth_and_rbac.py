from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models import AuditLog, UserRole


def authorization(user_id) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def lead_payload(email: str = "contact@synthetic-billing.example") -> dict[str, object]:
    return {
        "company_name": "Synthetic Billing Partners",
        "contact_name": "Demo Contact",
        "email": email,
        "industry": "Medical Billing / RCM",
        "location": "Austin, TX",
    }


def test_password_hashing() -> None:
    hashed_password = hash_password("correct-horse-battery")
    assert hashed_password != "correct-horse-battery"
    assert verify_password("correct-horse-battery", hashed_password)
    assert not verify_password("incorrect-password", hashed_password)


def test_login_success_and_failure(client: TestClient, user_factory, database: Session) -> None:
    user_factory(email="seller@example.com", password="correct-horse-battery")

    response = client.post(
        "/auth/login", json={"email": "seller@example.com", "password": "correct-horse-battery"}
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"

    failed_response = client.post(
        "/auth/login", json={"email": "seller@example.com", "password": "wrong-password"}
    )
    assert failed_response.status_code == 401
    actions = set(database.scalars(select(AuditLog.action)).all())
    assert {"auth.login", "auth.login_failed"}.issubset(actions)


def test_register_rejects_client_supplied_role(client: TestClient) -> None:
    rejected_response = client.post(
        "/auth/register",
        json={
            "full_name": "New User",
            "email": "new.user@example.com",
            "password": "correct-horse-battery",
            "role": "admin",
        },
    )
    assert rejected_response.status_code == 422

    response = client.post(
        "/auth/register",
        json={
            "full_name": "New User",
            "email": "new.user@example.com",
            "password": "correct-horse-battery",
        },
    )
    assert response.status_code == 201
    assert response.json()["role"] == "sales_agent"


def test_jwt_protects_lead_endpoint(client: TestClient) -> None:
    response = client.get("/leads")
    assert response.status_code == 401


def test_sales_agent_cannot_view_another_agents_lead(
    client: TestClient, user_factory, admin_headers: dict[str, str], database: Session
) -> None:
    first_agent = user_factory(email="first.agent@example.com")
    second_agent = user_factory(email="second.agent@example.com")
    create_response = client.post(
        "/leads",
        json={**lead_payload(), "owner_id": str(second_agent.id)},
        headers=admin_headers,
    )
    lead_id = create_response.json()["id"]

    response = client.get(f"/leads/{lead_id}", headers=authorization(first_agent.id))
    assert response.status_code == 403
    assert database.scalar(select(AuditLog).where(AuditLog.action == "access_denied")) is not None


def test_reviewer_cannot_edit_lead(
    client: TestClient, user_factory, admin_headers: dict[str, str]
) -> None:
    reviewer = user_factory(email="reviewer@example.com", role=UserRole.REVIEWER)
    created = client.post("/leads", json=lead_payload(), headers=admin_headers).json()

    read_response = client.get(f"/leads/{created['id']}", headers=authorization(reviewer.id))
    assert read_response.status_code == 200

    response = client.patch(
        f"/leads/{created['id']}",
        json={"status": "qualified"},
        headers=authorization(reviewer.id),
    )
    assert response.status_code == 403


def test_lead_lifecycle_creates_audit_events(
    client: TestClient, admin_headers: dict[str, str], database: Session
) -> None:
    created = client.post("/leads", json=lead_payload(), headers=admin_headers).json()
    response = client.patch(
        f"/leads/{created['id']}", json={"status": "qualified"}, headers=admin_headers
    )
    assert response.status_code == 200
    response = client.delete(f"/leads/{created['id']}", headers=admin_headers)
    assert response.status_code == 204

    actions = set(database.scalars(select(AuditLog.action)).all())
    assert {"lead.created", "lead.updated", "lead.deleted"}.issubset(actions)


def test_admin_can_manage_users(
    client: TestClient,
    user_factory,
    admin_headers: dict[str, str],
) -> None:
    managed_user = user_factory(email="managed.user@example.com")

    response = client.get("/users", headers=admin_headers)
    assert response.status_code == 200
    assert len(response.json()) == 2

    response = client.patch(
        f"/users/{managed_user.id}/role", json={"role": "reviewer"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["role"] == "reviewer"

    response = client.patch(
        f"/users/{managed_user.id}/status", json={"is_active": False}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False
