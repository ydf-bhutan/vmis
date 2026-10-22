import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import (
    REFRESH_COOKIE_NAME,
)


def test_login_cookie_is_http_only_and_allows_native_client_in_development(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_db():
        yield object()

    async def fake_login(*args):
        return "access-token", "secret-refresh-token"

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = fake_db
    monkeypatch.setattr("app.modules.auth.routers.auth.login", fake_login)
    try:
        with TestClient(app, base_url="http://localhost:8000") as client:
            response = client.post(
                "/api/v1/auth/login",
                headers={"Origin": "http://localhost:3000"},
                json={"email": "person@example.com", "password": "password"},
            )
            assert response.status_code == 200
            assert response.json()["data"]["access_token"] == "access-token"
            assert "secret-refresh-token" not in response.text
            cookie = response.headers["set-cookie"]
            assert f"{REFRESH_COOKIE_NAME}=secret-refresh-token" in cookie
            assert "httponly" in cookie.lower()
            assert "samesite=lax" in cookie.lower()
            assert "path=/api/v1/auth" in cookie.lower()
            native_client_login = client.post(
                "/api/v1/auth/login",
                json={"email": "person@example.com", "password": "password"},
            )
            assert native_client_login.status_code == 200
            assert native_client_login.json()["success"] is True
            client.cookies.clear()
            assert client.post("/api/v1/auth/refresh").status_code == 401
    finally:
        app.dependency_overrides.clear()
