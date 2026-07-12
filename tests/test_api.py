from fastapi.testclient import TestClient

from app.backend.main import app


client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_query_rejects_mutation() -> None:
    response = client.post("/api/query", json={"sql": "DROP TABLE customers"})
    assert response.status_code == 400
