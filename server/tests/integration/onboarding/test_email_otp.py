"""Password-proven email verification never grants an unverified login session."""

import hashlib
import re
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.modules.audit.models import AuditOutbox
from app.modules.auth.models import AuthSession
from app.modules.auth.services.security import create_access_token, hash_refresh_token
from app.modules.emails.models import EmailJob
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.onboarding.services.email_verification import hash_code, token_for
from app.modules.users.models import User

pytestmark = pytest.mark.asyncio
PASSWORD = "otp-registration-password-123"


async def pending_account(client, db):
    email = f"otp-{uuid.uuid4().hex}@example.com"
    credentials = {"email": email, "password": PASSWORD}
    created = await client.post(
        "/api/v1/auth/register",
        json={**credentials, "first_name": "OTP volunteer"},
    )
    assert created.status_code == 201
    account = created.json()["data"]
    assert re.fullmatch(r"otp\.volunteer\.[0-9a-f]{12}", account["username"])
    session = await client.post(
        "/api/v1/auth/email-verification/session", json=credentials
    )
    assert session.status_code == 200
    assert not session.cookies.get("vmis_refresh")
    headers = {
        "Authorization": "Bearer " + session.json()["data"]["verification_token"]
    }
    # Starting the session sends the first code, so the page opens ready.
    data = session.json()["data"]["challenge"]
    assert data and data["verification_id"]
    user = await db.get(User, uuid.UUID(account["id"]))
    code = token_for(uuid.UUID(data["verification_id"]), get_settings())
    return user, credentials, headers, data, code


async def test_otp_is_hashed_deliverable_and_no_login_or_api_access_precedes_verification(
    api_client, db_session
):
    user, credentials, headers, data, code = await pending_account(
        api_client, db_session
    )
    identifier = uuid.UUID(data["verification_id"])
    assert re.fullmatch(r"[0-9]{6}", code)
    assert "development_token" not in data and "code" not in data
    record = await db_session.get(EmailVerification, identifier)
    assert record.token_hash == hash_code(identifier, code, get_settings())
    assert record.token_hash != hashlib.sha256(code.encode()).hexdigest()
    assert record.expires_at <= now() + timedelta(minutes=10)
    login = await api_client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 403
    assert login.json()["detail"]["code"] == "EMAIL_VERIFICATION_REQUIRED"
    assert not api_client.cookies.get("vmis_refresh")
    assert not await db_session.scalar(
        select(AuthSession.id).where(AuthSession.user_id == user.id)
    )
    for path in ("/api/v1/auth/me", "/api/v1/me/profile", "/api/v1/users"):
        assert (await api_client.get(path, headers=headers)).status_code == 401
    legacy = create_access_token(user.id, get_settings())
    assert (
        await api_client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {legacy}"}
        )
    ).status_code == 401
    job = EmailJob(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email=user.email,
        template_name="EMAIL_VERIFICATION",
        context={"verification_id": str(identifier), "user_id": str(user.id)},
        idempotency_key="otp-render-test",
    )
    message = await render(
        db_session,
        job,
        get_settings().model_copy(
            update={"email_from_address": "no-reply@example.com"}
        ),
    )
    assert code in message.get_body(preferencelist=("plain",)).get_content()
    assert set(job.context) == {"verification_id", "user_id"}
    event = await db_session.scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "email.VERIFICATION_REQUESTED",
            WorkflowEvent.recipient_user_id == user.id,
        )
    )
    assert set(event.payload) == {"verification_id", "user_id"}

    old_refresh = AuthSession(
        user_id=user.id,
        token_hash=hash_refresh_token("old-unverified-refresh"),
        expires_at=now() + timedelta(days=1),
    )
    db_session.add(old_refresh)
    await db_session.commit()
    confirmed = await api_client.post(
        "/api/v1/auth/email-verification/confirm",
        headers=headers,
        json={"verification_id": str(identifier), "code": code},
    )
    assert confirmed.status_code == 200
    await db_session.refresh(user)
    await db_session.refresh(old_refresh)
    assert user.email_verified_at and user.auth_version == 1 and old_refresh.revoked_at
    [verified] = await db_session.scalars(
        select(AuditOutbox.payload).where(
            AuditOutbox.payload["entity_id"].astext == str(user.id),
            AuditOutbox.payload["action"].astext == "EMAIL_VERIFIED",
        )
    )
    assert verified["target_snapshot"]["email"] == user.email
    assert verified["changes"] == {}
    assert str(identifier) not in str(verified)
    assert (
        await api_client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {legacy}"}
        )
    ).status_code == 401
    assert (
        await api_client.post(
            "/api/v1/auth/email-verification/confirm",
            headers=headers,
            json={"verification_id": str(identifier), "code": code},
        )
    ).status_code == 401
    with pytest.raises(SuppressedEmail):
        await render(db_session, job, get_settings())
    login = await api_client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    signed_in = {"Authorization": "Bearer " + login.json()["data"]["access_token"]}
    response = await api_client.get("/api/v1/auth/me", headers=signed_in)
    assert response.status_code == 200
    assert response.json()["data"]["id"] == str(user.id)


async def test_wrong_codes_commit_attempt_limits_and_cannot_be_replayed(
    api_client, db_session
):
    user, _, headers, data, code = await pending_account(api_client, db_session)
    wrong = "000000" if code != "000000" else "000001"
    for attempt in range(1, 6):
        response = await api_client.post(
            "/api/v1/auth/email-verification/confirm",
            headers=headers,
            json={"verification_id": data["verification_id"], "code": wrong},
        )
        assert response.status_code == (429 if attempt == 5 else 400)
        record = await db_session.get(
            EmailVerification,
            uuid.UUID(data["verification_id"]),
            populate_existing=True,
        )
        assert record.failed_attempts == attempt
    assert record.consumed_at is not None
    assert (
        await api_client.post(
            "/api/v1/auth/email-verification/confirm",
            headers=headers,
            json={"verification_id": data["verification_id"], "code": code},
        )
    ).status_code == 400
    await db_session.refresh(user)
    assert user.email_verified_at is None


async def test_resends_invalidate_previous_codes_and_are_bounded_per_account(
    api_client, db_session
):
    user, _, headers, first, code = await pending_account(api_client, db_session)
    user_id = user.id
    response = await api_client.post(
        "/api/v1/auth/email-verification/request", headers=headers
    )
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
    for _ in range(4):
        record = await db_session.scalar(
            select(EmailVerification).where(
                EmailVerification.user_id == user_id,
                EmailVerification.consumed_at.is_(None),
            )
        )
        record.created_at = now() - timedelta(seconds=61)
        await db_session.commit()
        response = await api_client.post(
            "/api/v1/auth/email-verification/request", headers=headers
        )
        assert response.status_code == 200
    assert (
        await api_client.post(
            "/api/v1/auth/email-verification/request", headers=headers
        )
    ).status_code == 429
    assert (
        await api_client.post(
            "/api/v1/auth/email-verification/confirm",
            headers=headers,
            json={"verification_id": first["verification_id"], "code": code},
        )
    ).status_code == 400
    assert (
        await db_session.scalar(
            select(func.count())
            .select_from(EmailVerification)
            .where(
                EmailVerification.user_id == user_id,
                EmailVerification.consumed_at.is_(None),
            )
        )
        == 1
    )


async def test_expired_foreign_and_malformed_codes_fail_without_verifying_email(
    api_client, db_session
):
    user, _, headers, data, code = await pending_account(api_client, db_session)
    _, _, foreign, _, _ = await pending_account(api_client, db_session)
    body = {"verification_id": data["verification_id"], "code": code}
    assert (
        await api_client.post(
            "/api/v1/auth/email-verification/confirm", headers=foreign, json=body
        )
    ).status_code == 400
    for invalid in ("12345", "1234567", "abcdef", 123456):
        assert (
            await api_client.post(
                "/api/v1/auth/email-verification/confirm",
                headers=headers,
                json={**body, "code": invalid},
            )
        ).status_code == 422
    record = await db_session.get(EmailVerification, uuid.UUID(data["verification_id"]))
    assert record.failed_attempts == 0
    record.created_at, record.expires_at = (
        now() - timedelta(minutes=11),
        now() - timedelta(seconds=1),
    )
    await db_session.commit()
    assert (
        await api_client.post(
            "/api/v1/auth/email-verification/confirm", headers=headers, json=body
        )
    ).status_code == 400
    await db_session.refresh(user)
    assert user.email_verified_at is None


async def test_username_is_generated_and_verified_owner_can_change_it(workflow):
    client, db = workflow["client"], workflow["db"]
    user, credentials, headers, data, code = await pending_account(client, db)
    assert (
        await client.post(
            "/api/v1/auth/email-verification/confirm",
            headers=headers,
            json={"verification_id": data["verification_id"], "code": code},
        )
    ).status_code == 200
    login = await client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    headers = {"Authorization": "Bearer " + login.json()["data"]["access_token"]}
    desired = "my_new_username"
    assert (
        await client.patch(
            "/api/v1/me/profile", headers=headers, json={"username": desired}
        )
    ).status_code == 200
    identity = await client.get("/api/v1/auth/me", headers=headers)
    assert identity.json()["data"]["username"] == desired
    other = await db.get(User, workflow["users"]["other_volunteer"])
    assert (
        await client.patch(
            "/api/v1/me/profile",
            headers=headers,
            json={"username": other.username.upper()},
        )
    ).status_code == 409
    assert (
        await client.patch(
            "/api/v1/me/profile", headers=headers, json={"username": None}
        )
    ).status_code == 422
    await db.refresh(user)
    assert user.username == desired


async def test_a_new_session_reuses_the_live_code_instead_of_sending_another(
    api_client, db_session
):
    user, credentials, _, first, _ = await pending_account(api_client, db_session)
    again = await api_client.post(
        "/api/v1/auth/email-verification/session", json=credentials
    )
    assert again.status_code == 200
    challenge = again.json()["data"]["challenge"]
    assert challenge["verification_id"] == first["verification_id"]
    sent = await db_session.scalar(
        select(func.count())
        .select_from(WorkflowEvent)
        .where(
            WorkflowEvent.topic == "email.VERIFICATION_REQUESTED",
            WorkflowEvent.recipient_user_id == user.id,
        )
    )
    assert sent == 1

    # Once that code has expired, a new session sends a fresh one.
    record = await db_session.get(
        EmailVerification, uuid.UUID(first["verification_id"])
    )
    record.created_at = now() - timedelta(minutes=11)
    record.expires_at = now() - timedelta(seconds=1)
    await db_session.commit()
    fresh = await api_client.post(
        "/api/v1/auth/email-verification/session", json=credentials
    )
    assert fresh.json()["data"]["challenge"]["verification_id"] not in (
        None,
        first["verification_id"],
    )
