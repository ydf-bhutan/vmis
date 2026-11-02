"""Verification cookies restore OTP progress without granting private access."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.modules.auth.services.verification_session import VERIFICATION_COOKIE_NAME
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.users.models import UserStatus
from tests.integration.onboarding.test_email_otp import pending_account

pytestmark = pytest.mark.asyncio
BASE = "/api/v1/auth/email-verification"


@pytest.mark.parametrize("intent", ["cluster", "dzongkhag"])
async def test_coordinator_intent_survives_otp_refresh_without_private_access(
    api_client, db_session, intent
):
    _, credentials, headers, challenge, _ = await pending_account(
        api_client, db_session
    )
    session = await api_client.post(
        f"{BASE}/session", json={**credentials, "registration_intent": intent}
    )
    assert session.status_code == 200
    resumed = await api_client.post(f"{BASE}/resume")
    assert resumed.json()["data"]["registration_intent"] == intent
    assert (
        resumed.json()["data"]["challenge"]["verification_id"]
        == challenge["verification_id"]
    )
    assert (await api_client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    assert (
        await api_client.post(
            f"{BASE}/session",
            json={**credentials, "registration_intent": "https://attacker.example"},
        )
    ).status_code == 422


async def test_refresh_restores_existing_challenge_without_another_email(
    api_client, db_session
):
    user, _, headers, challenge, _ = await pending_account(api_client, db_session)
    cookie = api_client.cookies.get(VERIFICATION_COOKIE_NAME)
    assert cookie and not api_client.cookies.get("vmis_refresh")
    resumed = await api_client.post(f"{BASE}/resume")
    assert resumed.status_code == 200
    assert resumed.headers["cache-control"] == "no-store"
    data = resumed.json()["data"]
    assert data["user_id"] == str(user.id)
    assert data["email"] == user.email
    assert data["verification_token"] == cookie
    assert data["challenge"]["verification_id"] == challenge["verification_id"]
    assert data["challenge"]["expires_at"] == challenge["expires_at"]
    assert not any(key in data for key in ("code", "password", "access_token"))
    assert (
        await db_session.scalar(
            select(func.count())
            .select_from(EmailVerification)
            .where(EmailVerification.user_id == user.id)
        )
        == 1
    )
    assert (
        await db_session.scalar(
            select(func.count())
            .select_from(WorkflowEvent)
            .where(
                WorkflowEvent.recipient_user_id == user.id,
                WorkflowEvent.topic == "email.VERIFICATION_REQUESTED",
            )
        )
        == 1
    )
    assert (await api_client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    assert (await api_client.post("/api/v1/auth/refresh")).status_code == 401


async def test_confirmation_after_refresh_creates_full_session_and_clears_pending_cookie(
    api_client, db_session
):
    user, _, headers, challenge, code = await pending_account(api_client, db_session)
    resumed = await api_client.post(f"{BASE}/resume")
    confirmation = await api_client.post(
        f"{BASE}/confirm",
        headers={
            "Authorization": f"Bearer {resumed.json()['data']['verification_token']}"
        },
        json={"verification_id": challenge["verification_id"], "code": code},
    )
    assert confirmation.status_code == 200
    assert not api_client.cookies.get(VERIFICATION_COOKIE_NAME)
    assert api_client.cookies.get("vmis_refresh")
    refresh = await api_client.post("/api/v1/auth/refresh")
    assert refresh.status_code == 200
    identity = await api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {refresh.json()['data']['access_token']}"},
    )
    assert identity.json()["data"]["id"] == str(user.id)
    assert (
        await api_client.post(f"{BASE}/request", headers=headers)
    ).status_code == 401
    assert (await api_client.post(f"{BASE}/resume")).json()["data"] is None


@pytest.mark.parametrize(
    "change", ["password", "email", "deletion", "status", "version", "expiry", "tamper"]
)
async def test_resume_rejects_changed_or_expired_credentials(
    api_client, db_session, change
):
    user, _, _, _, _ = await pending_account(api_client, db_session)
    token = api_client.cookies.get(VERIFICATION_COOKIE_NAME)
    if change == "password":
        user.password_changed_at = datetime.now(UTC)
    elif change == "email":
        user.email = f"changed-{uuid.uuid4().hex}@example.com"
    elif change == "deletion":
        user.deleted_at = datetime.now(UTC)
        user.status = UserStatus.DEACTIVATED
        user.deleted_by_user_id = user.id
        user.deletion_reason = "Synthetic deletion for verification expiry test"
    elif change == "status":
        user.status = UserStatus.DEACTIVATED
    elif change == "version":
        user.auth_version += 1
    elif change == "expiry":
        settings = get_settings()
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
        )
        claims["exp"] = datetime.now(UTC) - timedelta(seconds=1)
        token = jwt.encode(claims, settings.jwt_secret_key, algorithm="HS256")
    else:
        token = "invalid-token"
    await db_session.commit()
    response = await api_client.post(
        f"{BASE}/resume", headers={"Cookie": f"{VERIFICATION_COOKIE_NAME}={token}"}
    )
    assert response.status_code == 401
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert response.headers["cache-control"] == "no-store"
    assert not api_client.cookies.get("vmis_refresh")


async def test_cookie_scope_cancellation_and_origin_checks(api_client, db_session):
    assert (await api_client.post(f"{BASE}/resume")).json()["data"] is None
    _, credentials, _, _, _ = await pending_account(api_client, db_session)
    started = await api_client.post(f"{BASE}/session", json=credentials)
    cookie = started.headers["set-cookie"].lower()
    for flag in (
        "httponly",
        "samesite=lax",
        "max-age=900",
        "path=/api/v1/auth/email-verification",
    ):
        assert flag in cookie
    for method, path in (("POST", "resume"), ("DELETE", "session")):
        response = await api_client.request(
            method, f"{BASE}/{path}", headers={"Origin": "https://attacker.example"}
        )
        assert response.status_code == 403
    assert (await api_client.delete(f"{BASE}/session")).status_code == 200
    assert (await api_client.post(f"{BASE}/resume")).json()["data"] is None
