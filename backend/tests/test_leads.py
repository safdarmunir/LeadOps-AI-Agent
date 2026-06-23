from fastapi.testclient import TestClient


def lead_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "company_name": "Northwind Medical Billing",
        "contact_name": "Amina Rahman",
        "email": "amina@northwind-billing.example",
        "industry": "Medical Billing / RCM",
        "location": "Austin, TX",
        "employee_count": 35,
        "lead_source": "synthetic_demo",
    }
    payload.update(overrides)
    return payload


def create_lead(
    client: TestClient, headers: dict[str, str], **overrides: object
) -> dict[str, object]:
    response = client.post("/leads", json=lead_payload(**overrides), headers=headers)
    assert response.status_code == 201
    return response.json()


def test_create_and_read_lead(client: TestClient, admin_headers: dict[str, str]) -> None:
    created = create_lead(client, admin_headers)
    response = client.get(f"/leads/{created['id']}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["company_name"] == "Northwind Medical Billing"
    assert response.json()["status"] == "new"


def test_filter_leads_by_status_industry_location_and_search(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    create_lead(
        client,
        admin_headers,
        company_name="Atlas RCM",
        email="atlas@billing.example",
        status="qualified",
    )
    create_lead(
        client,
        admin_headers,
        company_name="Harbor Dental Support",
        email="harbor@dental.example",
        industry="Dental Billing",
        location="Miami, FL",
    )
    response = client.get(
        "/leads",
        params={"status": "qualified", "industry": "medical", "search": "atlas"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["company_name"] == "Atlas RCM"
    response = client.get(
        "/leads",
        params={"location": "miami", "limit": 1, "offset": 0},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["limit"] == 1


def test_status_filter_returns_only_matching_visible_records(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    create_lead(
        client,
        admin_headers,
        company_name="Lost Billing Group",
        email="lost@billing.example",
        status="lost",
    )
    create_lead(
        client,
        admin_headers,
        company_name="New Billing Group",
        email="new@billing.example",
        status="new",
    )

    response = client.get("/leads", params={"status": "lost"}, headers=admin_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == len(body["items"]) == 1
    assert [lead["status"] for lead in body["items"]] == ["lost"]


def test_update_lead(client: TestClient, admin_headers: dict[str, str]) -> None:
    created = create_lead(client, admin_headers)
    response = client.patch(
        f"/leads/{created['id']}",
        json={"status": "follow_up", "notes": "Synthetic follow-up scheduled."},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "follow_up"
    assert response.json()["notes"] == "Synthetic follow-up scheduled."


def test_delete_lead(client: TestClient, admin_headers: dict[str, str]) -> None:
    created = create_lead(client, admin_headers)
    response = client.delete(f"/leads/{created['id']}", headers=admin_headers)
    assert response.status_code == 204
    assert client.get(f"/leads/{created['id']}", headers=admin_headers).status_code == 404
