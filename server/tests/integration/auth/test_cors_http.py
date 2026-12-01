from fastapi.testclient import TestClient

from app.main import app


def test_preflight_cache_preserves_origin_and_header_checks() -> None:
    client = TestClient(app)
    allowed = client.options(
        "/api/v1/auth/me",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers["access-control-max-age"] == "3600"
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    rejected = client.options(
        "/api/v1/auth/me",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers
