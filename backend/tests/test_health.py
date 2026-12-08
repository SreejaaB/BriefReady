from app import create_app
from app.config import Config


class NoKeyConfig(Config):
    TESTING = True
    GEMINI_API_KEY = ""


class KeyConfig(Config):
    TESTING = True
    GEMINI_API_KEY = "test-key-not-real"


def test_health_ok_without_key():
    client = create_app(NoKeyConfig).test_client()
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["gemini_configured"] is False


def test_health_never_returns_key():
    client = create_app(KeyConfig).test_client()
    response = client.get("/api/health")
    assert response.get_json()["gemini_configured"] is True
    assert "test-key-not-real" not in response.get_data(as_text=True)


def test_unknown_route_returns_json_404():
    client = create_app(NoKeyConfig).test_client()
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Not found", "code": "not_found"}
