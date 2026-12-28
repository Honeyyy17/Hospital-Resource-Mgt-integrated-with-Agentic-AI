from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_is_independent_of_the_database():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api-gateway"}
    assert response.headers["x-request-id"]


def test_capability_document_reports_three_agents_implemented():
    response = client.get("/api/v1")
    assert response.status_code == 200
    body = response.json()
    assert body["agents"] == [
        "TriageAgent",
        "AppointmentAgent",
        "ResourceBrokerAgent",
        "SurgeAgent",
        "AlertRoutingAgent",
        "SafetyAgent",
    ]
    assert body["agents_implemented"] is True
    assert body["authoritative_store"] == "postgresql"
    assert body["phase"] == 8


def test_metrics_are_exposed():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"mediflow_http_requests_total" in response.content
