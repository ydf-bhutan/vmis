"""Real HTTP, dependencies, password hashing, repositories and PostgreSQL."""

from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.audit.models import AuditOutbox
from app.modules.auth.models import AuthSession
from app.modules.auth.services.security import (
    REFRESH_COOKIE_NAME,
    hash_refresh_token,
)
from app.modules.users.models import User, UserStatus
from tests.support.auth import PASSWORD, bearer, sign_in

pytestmark = pytest.mark.asyncio


async def test_login_persists_hashed_session_and_returns_private_identity(
    api_client: httpx.AsyncClient, db_session: AsyncSession, auth_user: User
):
    response = await sign_in(api_client, auth_user)
    data = response.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == get_settings().access_token_minutes * 60
    cookie = response.headers["set-cookie"]
    for flag in ("httponly", "secure", "samesite=lax", "path=/api/v1/auth"):
        assert flag in cookie.lower()
    assert response.headers["cache-control"] == "no-store"
    refresh = api_client.cookies[REFRESH_COOKIE_NAME]
    assert refresh not in response.text
    persisted = (await db_session.scalars(select(AuthSession))).one()
    assert persisted.user_id == auth_user.id
    assert persisted.token_hash == hash_refresh_token(refresh)
    assert persisted.token_hash != refresh
    assert persisted.revoked_at is None
    await db_session.refresh(auth_user)
    assert auth_user.last_login_at is not None
    assert auth_user.failed_login_attempts == 0

    identity = await api_client.get("/api/v1/auth/me", headers=bearer(response))
    assert identity.status_code == 200
    assert identity.headers["cache-control"] == "no-store"
    assert identity.json()["data"]["id"] == str(auth_user.id)
    assert identity.json()["data"]["permissions"] == []
    for secret in ("password_hash", "token_hash", PASSWORD, refresh):
        assert secret not in identity.text


@pytest.mark.parametrize(
    "reason", ["wrong_password", "unknown", "pending", "suspended", "deactivated"]
)
async def test_rejected_login_has_generic_error_and_creates_no_session(
    api_client, db_session, auth_user, reason
):
    email, password = auth_user.email, PASSWORD
    if reason == "wrong_password":
        password = "incorrect-password"
    elif reason == "unknown":
        email = "unknown@example.com"
    else:
        auth_user.status = UserStatus(reason.upper())
        await db_session.commit()
    response = await api_client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid credentials"}
    assert "set-cookie" not in response.headers
    assert await db_session.scalar(select(func.count()).select_from(AuthSession)) == 0


async def test_failed_login_lockout_is_persisted_and_success_resets_failures(
    api_client, db_session, auth_user
):
    for _ in range(5):
        response = await api_client.post(
            "/api/v1/auth/login", json={"email": auth_user.email, "password": "wrong"}
        )
        assert response.status_code == 401
    await db_session.refresh(auth_user)
    assert auth_user.locked_until > datetime.now(UTC)
    assert auth_user.failed_login_attempts == 0
    blocked = await api_client.post(
        "/api/v1/auth/login", json={"email": auth_user.email, "password": PASSWORD}
    )
    assert blocked.status_code == 401
    auth_user.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    auth_user.failed_login_attempts = 2
    await db_session.commit()
    await sign_in(api_client, auth_user)
    await db_session.refresh(auth_user)
    assert auth_user.failed_login_attempts == 0
    assert auth_user.locked_until is None


async def refresh_with(api_client, token):
    return await api_client.post(
        "/api/v1/auth/refresh", headers={"Cookie": f"{REFRESH_COOKIE_NAME}={token}"}
    )


async def test_missed_refresh_response_returns_the_same_replacement(
    api_client, db_session, auth_user
):
    await sign_in(api_client, auth_user)
    first = api_client.cookies[REFRESH_COOKIE_NAME]
    api_client.cookies.clear()
    lost = await refresh_with(api_client, first)
    second = lost.cookies[REFRESH_COOKIE_NAME]
    api_client.cookies.clear()
    persisted = (await db_session.scalars(select(AuthSession))).one()
    rotated_at = persisted.rotated_at

    again = await refresh_with(api_client, first)
    assert again.status_code == 200
    assert again.cookies[REFRESH_COOKIE_NAME] == second
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(again))
    ).status_code == 200
    # Repeating does not extend the time the old token works.
    await db_session.refresh(persisted)
    assert persisted.rotated_at == rotated_at

    # Using the replacement retires the old token at once.
    api_client.cookies.clear()
    assert (await refresh_with(api_client, second)).status_code == 200
    api_client.cookies.clear()
    retired = await refresh_with(api_client, first)
    assert retired.status_code == 401
    assert "set-cookie" not in retired.headers


@pytest.mark.parametrize("ended", ["late", "logout", "password", "inactive"])
async def test_replaced_token_stops_working(api_client, db_session, auth_user, ended):
    signed_in = await sign_in(api_client, auth_user)
    first = api_client.cookies[REFRESH_COOKIE_NAME]
    second = (await api_client.post("/api/v1/auth/refresh")).cookies[
        REFRESH_COOKIE_NAME
    ]
    persisted = (await db_session.scalars(select(AuthSession))).one()
    if ended == "late":
        persisted.rotated_at -= timedelta(seconds=61)
        await db_session.commit()
    elif ended == "logout":
        # The browser never received the second token, so it signs out with the first.
        api_client.cookies.clear()
        assert (
            await api_client.post(
                "/api/v1/auth/logout",
                headers={"Cookie": f"{REFRESH_COOKIE_NAME}={first}"},
            )
        ).status_code == 200
    elif ended == "password":
        changed = await api_client.post(
            "/api/v1/auth/change-password",
            headers=bearer(signed_in),
            json={
                "current_password": PASSWORD,
                "new_password": "A-different-password-42",
            },
        )
        assert changed.status_code == 200
    else:
        auth_user.status = UserStatus.DEACTIVATED
        await db_session.commit()
    api_client.cookies.clear()
    assert (await refresh_with(api_client, first)).status_code == 401
    if ended != "late":
        assert (await refresh_with(api_client, second)).status_code == 401


async def test_refresh_rotation_rejects_replay_and_logout_revokes_session(
    api_client, db_session, auth_user
):
    await sign_in(api_client, auth_user)
    old_refresh = api_client.cookies[REFRESH_COOKIE_NAME]
    rotated = await api_client.post("/api/v1/auth/refresh")
    assert rotated.status_code == 200
    assert rotated.headers["cache-control"] == "no-store"
    new_refresh = api_client.cookies[REFRESH_COOKIE_NAME]
    assert new_refresh != old_refresh
    persisted = (await db_session.scalars(select(AuthSession))).one()
    assert persisted.token_hash == hash_refresh_token(new_refresh)
    assert new_refresh not in rotated.text
    persisted.rotated_at -= timedelta(minutes=2)
    await db_session.commit()

    replay = await api_client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"{REFRESH_COOKIE_NAME}={old_refresh}"},
    )
    assert replay.status_code == 401
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(rotated))
    ).status_code == 200
    logged_out = await api_client.post("/api/v1/auth/logout")
    assert logged_out.status_code == 200
    assert logged_out.headers["cache-control"] == "no-store"
    assert "max-age=0" in logged_out.headers["set-cookie"].lower()
    assert REFRESH_COOKIE_NAME not in api_client.cookies
    await db_session.refresh(persisted)
    assert persisted.revoked_at is not None
    payloads = list(
        await db_session.scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["actor_user_id"].astext == str(auth_user.id)
            )
        )
    )
    assert sorted(item["action"] for item in payloads) == [
        "SESSION_REVOKED",
        "SIGN_IN",
    ]
    for secret in (old_refresh, new_refresh, persisted.token_hash):
        assert secret not in str(payloads)
    replay = await api_client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"{REFRESH_COOKIE_NAME}={new_refresh}"},
    )
    assert replay.status_code == 401


@pytest.mark.parametrize("state", ["expired", "revoked", "inactive", "unknown"])
async def test_refresh_rejects_invalid_persisted_session(
    api_client, db_session, auth_user, state
):
    await sign_in(api_client, auth_user)
    persisted = (await db_session.scalars(select(AuthSession))).one()
    if state == "expired":
        persisted.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    elif state == "revoked":
        persisted.revoked_at = datetime.now(UTC)
    elif state == "inactive":
        auth_user.status = UserStatus.SUSPENDED
    else:
        persisted.token_hash = hash_refresh_token("a-different-refresh-token")
    await db_session.commit()
    response = await api_client.post("/api/v1/auth/refresh")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired refresh session"
    assert "set-cookie" not in response.headers


async def test_missing_refresh_and_repeated_logout_are_safe(api_client):
    assert (await api_client.post("/api/v1/auth/refresh")).status_code == 401
    for _ in range(2):
        response = await api_client.post("/api/v1/auth/logout")
        assert response.status_code == 200
        assert response.json()["data"] is None


@pytest.mark.parametrize("path", ["login", "refresh", "logout"])
@pytest.mark.parametrize("origin", [None, "https://untrusted.example"])
async def test_cookie_endpoints_reject_missing_and_untrusted_origins(
    api_client, db_session, auth_user, path, origin
):
    await sign_in(api_client, auth_user)
    request = api_client.build_request(
        "POST",
        f"/api/v1/auth/{path}",
        json={"email": auth_user.email, "password": PASSWORD},
    )
    request.headers.pop("origin", None)
    if origin:
        request.headers["origin"] = origin
    response = await api_client.send(request)
    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid request origin"
    assert "set-cookie" not in response.headers
    sessions = (await db_session.scalars(select(AuthSession))).all()
    assert len(sessions) == 1
    assert sessions[0].revoked_at is None


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "invalid", "password": PASSWORD},
        {"email": "person@example.com", "password": ""},
        {"email": "person@example.com", "password": "a" * 129},
    ],
)
async def test_login_request_validation_rejects_invalid_payloads(api_client, payload):
    response = await api_client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 422
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("kind", ["missing", "malformed", "expired", "inactive"])
async def test_me_enforces_bearer_identity(api_client, db_session, auth_user, kind):
    response = await sign_in(api_client, auth_user)
    headers = bearer(response)
    if kind == "missing":
        headers = {}
    elif kind == "malformed":
        headers = {"Authorization": "Bearer invalid-token"}
    elif kind == "expired":
        settings = get_settings()
        claims = jwt.decode(
            response.json()["data"]["access_token"],
            settings.jwt_secret_key,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
        )
        claims["exp"] = datetime.now(UTC) - timedelta(seconds=1)
        headers = {
            "Authorization": f"Bearer {jwt.encode(claims, settings.jwt_secret_key, algorithm='HS256')}"
        }
    else:
        auth_user.status = UserStatus.SUSPENDED
        await db_session.commit()
    assert (await api_client.get("/api/v1/auth/me", headers=headers)).status_code == 401
