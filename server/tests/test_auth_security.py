import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.models import AuthSession
from app.modules.auth.services.auth import login, rotate_refresh
from app.modules.auth.services.security import (
    REFRESH_COOKIE_NAME,
    create_access_token,
    decode_access_token,
    hash_refresh_token,
    new_refresh_token,
)
from app.modules.users.models import User, UserStatus
from app.modules.users.schemas import VolunteerRegister


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://test:test@localhost:5432/test",
        app_env="development",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
        cors_origins=["http://localhost:3000"],
        refresh_cookie_secure=False,
    )


def test_access_token_rejects_wrong_type_and_tampering(settings: Settings) -> None:
    user_id = uuid.uuid4()
    token = create_access_token(user_id, settings)
    assert decode_access_token(token, settings) == user_id

    refresh_claims = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    refresh_claims["typ"] = "refresh"
    wrong_type = jwt.encode(refresh_claims, settings.jwt_secret_key, algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(wrong_type, settings)
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token + "tampered", settings)


def test_refresh_tokens_are_random_and_only_hash_is_stored() -> None:
    first = new_refresh_token()
    second = new_refresh_token()
    assert first != second
    assert first not in hash_refresh_token(first)
    assert len(hash_refresh_token(first)) == 64


def test_password_version_handles_same_second_and_stale_refresh(settings, monkeypatch):
    from app.modules.auth.services import security

    base = datetime.now(UTC).replace(microsecond=0)
    changed = base + timedelta(microseconds=20)
    issued = base + timedelta(microseconds=30)

    class Clock:
        @staticmethod
        def now(_tz):
            return issued

    monkeypatch.setattr(security, "datetime", Clock)
    user_id = uuid.uuid4()
    fresh = create_access_token(user_id, settings, password_changed_at=changed)
    assert (
        decode_access_token(
            fresh, settings, password_changed_at=changed, validate_password_version=True
        )
        == user_id
    )
    # Even a later-issued token from a refresh that observed the old password
    # version cannot survive the change.
    stale = create_access_token(user_id, settings)
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            stale, settings, password_changed_at=changed, validate_password_version=True
        )
    legacy_claims = jwt.decode(fresh, settings.jwt_secret_key, algorithms=["HS256"])
    del legacy_claims["pwd_changed_at"]
    legacy_claims["iat"] = int(base.timestamp())
    legacy = jwt.encode(legacy_claims, settings.jwt_secret_key, algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            legacy,
            settings,
            password_changed_at=changed,
            validate_password_version=True,
        )


@pytest.mark.asyncio
async def test_refresh_rotates_stored_hash_and_issues_access_token(
    settings: Settings,
) -> None:
    old_token = new_refresh_token()
    user = User(
        id=uuid.uuid4(),
        email="person@example.com",
        username="person",
        password_hash="unused",
        status=UserStatus.ACTIVE,
    )
    auth_session = AuthSession(
        user_id=user.id,
        token_hash=hash_refresh_token(old_token),
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    session = AsyncMock()
    session.scalar.return_value = auth_session
    session.get.return_value = user

    access, new_token = await rotate_refresh(session, old_token, settings)

    assert new_token != old_token
    assert auth_session.token_hash == hash_refresh_token(new_token)
    assert decode_access_token(access, settings) == user.id
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_expired_refresh_cannot_rotate(settings: Settings) -> None:
    old_token = new_refresh_token()
    session = AsyncMock()
    session.scalar.return_value = AuthSession(
        user_id=uuid.uuid4(),
        token_hash=hash_refresh_token(old_token),
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        await rotate_refresh(session, old_token, settings)
    assert error.value.status_code == 401
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_deactivated_user_cannot_log_in(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = User(
        id=uuid.uuid4(),
        email="deactivated@example.com",
        username="deactivated",
        password_hash="unused",
        status=UserStatus.DEACTIVATED,
    )
    monkeypatch.setattr(
        "app.modules.auth.services.auth.get_user_by_email_for_update",
        AsyncMock(return_value=user),
    )
    monkeypatch.setattr(
        "app.modules.auth.services.auth.verify_password", lambda *_: True
    )
    request = MagicMock()
    request.client.host = "127.0.0.1"

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        await login(AsyncMock(), user.email, "password", request, settings)

    assert error.value.status_code == 401


def test_volunteer_registration_normalizes_identity_and_rejects_bad_input() -> None:
    volunteer = VolunteerRegister(
        email="Person@Example.com",
        username="Person.ONE",
        password="a-long-example-password",
        first_name="  Person  ",
        last_name="One",
    )
    assert volunteer.email == "person@example.com"
    assert volunteer.username == "person.one"
    assert volunteer.first_name == "Person"
    with pytest.raises(ValueError):
        VolunteerRegister(
            email="person@example.com",
            username="person",
            password="short",
            first_name=" ",
            last_name="One",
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
