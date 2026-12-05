from fastapi.testclient import TestClient
from structurebreak_api.main import app


def test_sensitive_api_requires_auth() -> None:
    client = TestClient(app)
    for path in [
        "/api/v1/positions",
        "/api/v1/risk",
        "/api/v1/approvals",
        "/api/v1/market/ticker",
        "/api/v1/data/coverage",
    ]:
        response = client.get(path)
        assert response.status_code == 401, path

    for path in ["/api/v1/backtests", "/api/v1/kill-switch", "/api/v1/ai/chat"]:
        response = client.post(path, json={})
        assert response.status_code == 401, path


def test_health_stays_public() -> None:
    client = TestClient(app)
    assert client.get("/health").status_code == 200
