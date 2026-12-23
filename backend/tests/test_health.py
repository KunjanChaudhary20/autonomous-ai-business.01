from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "AABOP"


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_endpoint():
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_customer_support_draft_classifies_refund_without_executing_it():
    response = client.post(
        "/api/agents/customer-support/draft",
        json={
            "customer_name": "Sam",
            "customer_message": "I want a refund for my order",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["category"] == "Refund or cancellation"
    assert data["priority"] == "high"
    assert data["requires_human_approval"] is True
    assert "No refund has been initiated." in data["draft_reply"]


def test_customer_support_draft_rejects_too_short_message():
    response = client.post(
        "/api/agents/customer-support/draft",
        json={"customer_message": "Hi"},
    )
    assert response.status_code == 422
