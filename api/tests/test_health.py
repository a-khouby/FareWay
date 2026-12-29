from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_api_ok():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["api"] == "ok"
    assert body["database"] in ("ok", "down")
