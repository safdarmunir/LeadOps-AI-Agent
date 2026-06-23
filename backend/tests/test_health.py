from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_returns_expected_service_status() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "leadops-api"}


def test_readiness_and_correlation_id_are_exposed() -> None:
    response = TestClient(app).get("/ready", headers={"X-Correlation-ID": "portfolio-check-1"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "leadops-api", "database": "ok"}
    assert response.headers["x-correlation-id"] == "portfolio-check-1"
