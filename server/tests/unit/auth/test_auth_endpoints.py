from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, Response

from app.modules.auth.routers import auth as router
from app.modules.auth.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    SetPasswordRequest,
)
from app.modules.auth.services.security import REFRESH_COOKIE_NAME
from app.modules.users.models import UserProfile
from tests.support.factories import make_request, make_user


@pytest.mark.parametrize(
    "origin", ["https://client.vmis.test", "https://api.vmis.test"]
)
def test_cookie_endpoints_accept_allowed_origins(auth_settings, origin):
    router.verify_cookie_request_origin(make_request(origin=origin), auth_settings)


@pytest.mark.parametrize(
    "origin",
    [
        None,
        "null",
        "https://attacker.example",
        "https://client.vmis.test.attacker.example",
    ],
)
def test_cookie_endpoints_reject_untrusted_or_missing_origin(auth_settings, origin):
    with pytest.raises(HTTPException) as error:
        router.verify_cookie_request_origin(make_request(origin=origin), auth_settings)
    assert error.value.status_code == 403


def test_only_development_allows_missing_origin(auth_settings):
    router.verify_cookie_request_origin(
        make_request(origin=None),
        auth_settings.model_copy(update={"app_env": "development"}),
    )


def test_verification_cookie_is_short_lived_http_only_and_secure(auth_settings):
    response = Response()
    router.set_verification_cookie(response, "synthetic-limited-proof", auth_settings)
    cookie = response.headers["set-cookie"].lower()
    for expected in (
        "httponly",
        "secure",
        "samesite=lax",
        "max-age=900",
        "path=/api/v1/auth/email-verification",
    ):
        assert expected in cookie
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_login_response_sets_private_scoped_cookie_without_exposing_refresh(
    monkeypatch, auth_settings, session_mock
):
    service = AsyncMock(return_value=("synthetic-access", "synthetic-refresh"))
    monkeypatch.setattr(router, "login", service)
    response = Response()
    data = LoginRequest(email="person@example.com", password=" password ")
    result = await router.login_endpoint(
        data, response, make_request(), session_mock, auth_settings
    )
    assert result.data.access_token == "synthetic-access"
    assert result.data.expires_in == auth_settings.access_token_minutes * 60
    assert "synthetic-refresh" not in result.model_dump_json()
    cookie = response.headers["set-cookie"].lower()
    for expected in ("httponly", "secure", "samesite=lax", "path=/api/v1/auth"):
        assert expected in cookie
    assert response.headers["cache-control"] == "no-store"
    assert service.await_args.args[2] == " password "


@pytest.mark.asyncio
async def test_rejected_origin_never_calls_login_service(
    monkeypatch, auth_settings, session_mock
):
    service = AsyncMock()
    monkeypatch.setattr(router, "login", service)
    with pytest.raises(HTTPException) as error:
        await router.login_endpoint(
            LoginRequest(email="person@example.com", password="password"),
            Response(),
            make_request(origin="https://attacker.example"),
            session_mock,
            auth_settings,
        )
    assert error.value.status_code == 403
    service.assert_not_awaited()


@pytest.mark.asyncio
async def test_refresh_requires_cookie_before_rotation(
    monkeypatch, auth_settings, session_mock
):
    service = AsyncMock()
    monkeypatch.setattr(router, "rotate_refresh", service)
    with pytest.raises(HTTPException) as error:
        await router.refresh_endpoint(
            make_request(), Response(), session_mock, auth_settings
        )
    assert error.value.status_code == 401
    service.assert_not_awaited()


@pytest.mark.asyncio
async def test_refresh_replaces_cookie_and_returns_only_access(
    monkeypatch, auth_settings, session_mock
):
    service = AsyncMock(return_value=("new-access", "new-refresh"))
    monkeypatch.setattr(router, "rotate_refresh", service)
    response = Response()
    request = make_request(cookie=f"{REFRESH_COOKIE_NAME}=old-refresh")
    result = await router.refresh_endpoint(
        request,
        response,
        session_mock,
        auth_settings,
    )
    service.assert_awaited_once_with(
        session_mock, "old-refresh", auth_settings, request=request
    )
    assert result.data.access_token == "new-access"
    assert "new-refresh" not in result.model_dump_json()
    assert "new-refresh" in response.headers["set-cookie"]


@pytest.mark.asyncio
@pytest.mark.parametrize("has_cookie", [False, True])
async def test_logout_clears_cookie_and_revokes_when_present(
    monkeypatch, auth_settings, session_mock, has_cookie
):
    service = AsyncMock()
    monkeypatch.setattr(router, "revoke_refresh", service)
    response = Response()
    result = await router.logout_endpoint(
        make_request(cookie=f"{REFRESH_COOKIE_NAME}=refresh" if has_cookie else None),
        response,
        session_mock,
        auth_settings,
    )
    assert result.data is None
    assert service.await_count == int(has_cookie)
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert "path=/api/v1/auth" in response.headers["set-cookie"].lower()
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_current_user_returns_identity_and_effective_permissions(
    monkeypatch, session_mock
):
    user = make_user()
    session_mock.get.return_value = UserProfile(first_name="Test", last_name="Person")
    permissions = AsyncMock(return_value={"users.read", "events.read"})
    monkeypatch.setattr(router, "get_user_permission_codes", permissions)
    response = Response()
    result = await router.me_endpoint(response, user, session_mock)
    assert result.data.id == user.id
    assert result.data.full_name == "Test Person"
    assert result.data.permissions == ["events.read", "users.read"]
    assert "password_hash" not in result.data.model_dump()
    assert response.headers["cache-control"] == "no-store"
    permissions.assert_awaited_once_with(session_mock, user.id)


@pytest.mark.asyncio
async def test_password_setup_delegates_validated_credentials(
    monkeypatch, session_mock
):
    service = AsyncMock()
    monkeypatch.setattr(router, "set_password_from_account_token", service)
    data = SetPasswordRequest(token="t" * 32, password="long-test-password")
    result = await router.set_password_endpoint(data, session_mock)
    service.assert_awaited_once_with(
        session_mock, data.token, data.password, request=None
    )
    assert result.data is None


@pytest.mark.asyncio
async def test_password_change_clears_cookie_after_service_success(
    monkeypatch, auth_settings, session_mock
):
    service = AsyncMock()
    monkeypatch.setattr(router, "change_password", service)
    actor = object()
    data = ChangePasswordRequest(
        current_password="old", new_password="long-new-password"
    )
    response = Response()
    result = await router.change_password_endpoint(
        data, response, actor, session_mock, auth_settings
    )
    service.assert_awaited_once_with(session_mock, actor, data)
    assert result.data is None
    assert "max-age=0" in response.headers["set-cookie"].lower()
