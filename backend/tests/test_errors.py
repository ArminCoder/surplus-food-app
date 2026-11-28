from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_unknown_route_uses_error_shape() -> None:
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    body = response.json()
    assert set(body.keys()) == {"code", "message"}
    assert body["code"] == "http_404"
