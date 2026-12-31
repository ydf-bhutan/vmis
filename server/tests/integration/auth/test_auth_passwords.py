"""Account links and authenticated password changes across real HTTP/DB layers."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services.ingestion import drain_batch
from app.modules.auth.models import AuthSession
from app.modules.auth.services import passwords
from app.modules.auth.services.security import REFRESH_COOKIE_NAME, verify_password
from app.modules.emails.models import EmailJob
from app.modules.onboarding.models import WorkflowEvent
from app.modules.users.models import UserStatus
from tests.support.auth import NEW_PASSWORD, PASSWORD, bearer, sign_in

pytestmark = pytest.mark.asyncio


async def account_notices(db):
    jobs = await db.scalars(
        select(EmailJob).where(EmailJob.template_name == "ACCOUNT_NOTICE")
    )
    rows = list(jobs)
    assert all(job.priority == 2 for job in rows)
    return [(job.recipient_email, job.context["notice"]) for job in rows]


async def test_invitation_activates_account_consumes_all_links_and_allows_login(
    api_client, db_session, auth_user, account_link
):
    auth_user.status = UserStatus.PENDING
    token, invitation = account_link(auth_user, purpose="INVITATION")
    _, sibling = account_link(auth_user)
    await db_session.commit()
    response = await api_client.post(
        "/api/v1/auth/set-password", json={"token": token, "password": NEW_PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["data"] is None
    await db_session.refresh(auth_user)
    await db_session.refresh(invitation)
    await db_session.refresh(sibling)
    assert auth_user.status == UserStatus.ACTIVE
    assert auth_user.email_verified_at is not None
    assert auth_user.password_changed_at is not None
    assert verify_password(NEW_PASSWORD, auth_user.password_hash)
    assert invitation.used_at is not None and sibling.used_at is not None
    replay = await api_client.post(
        "/api/v1/auth/set-password", json={"token": token, "password": PASSWORD}
    )
    assert replay.status_code == 400
    await sign_in(api_client, auth_user, NEW_PASSWORD)
    assert await account_notices(db_session) == []


async def test_recovery_invalidates_old_access_and_refresh_credentials(
    api_client, db_session, auth_user, account_link
):
    signed_in = await sign_in(api_client, auth_user)
    token, _ = account_link(auth_user)
    await db_session.commit()
    response = await api_client.post(
        "/api/v1/auth/set-password", json={"token": token, "password": NEW_PASSWORD}
    )
    assert response.status_code == 200
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(signed_in))
    ).status_code == 401
    assert (await api_client.post("/api/v1/auth/refresh")).status_code == 401
    persisted = (await db_session.scalars(select(AuthSession))).one()
    assert persisted.revoked_at is not None
    assert await account_notices(db_session) == [(auth_user.email, "PASSWORD_CHANGED")]
    fresh = await sign_in(api_client, auth_user, NEW_PASSWORD)
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(fresh))
    ).status_code == 200


@pytest.mark.parametrize("state", ["unknown", "expired", "used", "deactivated"])
async def test_invalid_account_link_does_not_change_password(
    api_client, db_session, auth_user, account_link, state
):
    token, action = account_link(auth_user)
    if state == "unknown":
        token = "unknown-account-token-that-is-long-enough"
    elif state == "expired":
        action.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    elif state == "used":
        action.used_at = datetime.now(UTC)
    else:
        auth_user.status = UserStatus.DEACTIVATED
    await db_session.commit()
    original = auth_user.password_hash
    response = await api_client.post(
        "/api/v1/auth/set-password", json={"token": token, "password": NEW_PASSWORD}
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired account token"
    await db_session.refresh(auth_user)
    assert auth_user.password_hash == original
    assert auth_user.password_changed_at is None


@pytest.mark.parametrize(
    "token,password",
    [("short", NEW_PASSWORD), ("x" * 32, "short"), ("x" * 32, "x" * 129)],
)
async def test_password_setup_request_validation(api_client, token, password):
    response = await api_client.post(
        "/api/v1/auth/set-password", json={"token": token, "password": password}
    )
    assert response.status_code == 422


async def test_change_password_revokes_all_devices_links_and_records_safe_audit(
    api_client, db_session, auth_user, account_link
):
    first_device = await sign_in(api_client, auth_user)
    first_refresh = api_client.cookies[REFRESH_COOKIE_NAME]
    second_device = await sign_in(api_client, auth_user)
    second_refresh = api_client.cookies[REFRESH_COOKIE_NAME]
    _, action = account_link(auth_user)
    await db_session.commit()
    response = await api_client.post(
        "/api/v1/auth/change-password",
        headers=bearer(second_device),
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert await account_notices(db_session) == [(auth_user.email, "PASSWORD_CHANGED")]
    assert REFRESH_COOKIE_NAME not in api_client.cookies
    for device in (first_device, second_device):
        assert (
            await api_client.get("/api/v1/auth/me", headers=bearer(device))
        ).status_code == 401
    for refresh in (first_refresh, second_refresh):
        rejected = await api_client.post(
            "/api/v1/auth/refresh",
            headers={"Cookie": f"{REFRESH_COOKIE_NAME}={refresh}"},
        )
        assert rejected.status_code == 401
    sessions = (await db_session.scalars(select(AuthSession))).all()
    assert len(sessions) == 2
    assert all(row.revoked_at is not None for row in sessions)
    await db_session.refresh(action)
    assert action.used_at is not None
    await db_session.refresh(auth_user)
    assert verify_password(NEW_PASSWORD, auth_user.password_hash)
    await db_session.commit()
    await drain_batch(db_session)
    audit = (
        await db_session.scalars(
            select(AuditLog).where(
                AuditLog.actor_user_id == auth_user.id,
                AuditLog.action == "PASSWORD_CHANGED",
            )
        )
    ).one()
    assert audit.changes == {"fields": ["password"], "sessions_revoked": True}
    assert audit.entity_id == auth_user.id
    event = (
        await db_session.scalars(
            select(WorkflowEvent).where(WorkflowEvent.topic == "user.PASSWORD_CHANGED")
        )
    ).one()
    assert event.payload["entity_id"] == str(auth_user.id)
    for secret in (
        PASSWORD,
        NEW_PASSWORD,
        first_refresh,
        second_refresh,
        auth_user.password_hash,
    ):
        assert secret not in str(audit.changes) + str(event.payload) + response.text
    old_login = await api_client.post(
        "/api/v1/auth/login", json={"email": auth_user.email, "password": PASSWORD}
    )
    assert old_login.status_code == 401
    await sign_in(api_client, auth_user, NEW_PASSWORD)


@pytest.mark.parametrize("reason", ["incorrect", "same"])
async def test_rejected_password_change_preserves_credentials_and_session(
    api_client, db_session, auth_user, reason
):
    signed_in = await sign_in(api_client, auth_user)
    original = auth_user.password_hash
    response = await api_client.post(
        "/api/v1/auth/change-password",
        headers=bearer(signed_in),
        json={
            "current_password": "wrong" if reason == "incorrect" else PASSWORD,
            "new_password": PASSWORD,
        },
    )
    assert response.status_code == 400
    assert "set-cookie" not in response.headers
    await db_session.refresh(auth_user)
    assert auth_user.password_hash == original
    assert auth_user.password_changed_at is None
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(signed_in))
    ).status_code == 200
    assert (await api_client.post("/api/v1/auth/refresh")).status_code == 200
    await db_session.commit()
    await drain_batch(db_session)
    assert (
        await db_session.scalar(
            select(AuditLog).where(AuditLog.action == "PASSWORD_CHANGED")
        )
        is None
    )


async def test_password_change_rejects_unauthenticated_and_target_user_payload(
    api_client, db_session, auth_user
):
    payload = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert (
        await api_client.post("/api/v1/auth/change-password", json=payload)
    ).status_code == 401
    signed_in = await sign_in(api_client, auth_user)
    response = await api_client.post(
        "/api/v1/auth/change-password",
        headers=bearer(signed_in),
        json={**payload, "user_id": str(auth_user.id)},
    )
    assert response.status_code == 422
    await db_session.refresh(auth_user)
    assert verify_password(PASSWORD, auth_user.password_hash)


async def test_password_change_lockout_is_shared_with_login(
    api_client, db_session, auth_user
):
    signed_in = await sign_in(api_client, auth_user)
    for _ in range(5):
        response = await api_client.post(
            "/api/v1/auth/change-password",
            headers=bearer(signed_in),
            json={"current_password": "incorrect", "new_password": NEW_PASSWORD},
        )
        assert response.status_code == 400
    blocked = await api_client.post(
        "/api/v1/auth/change-password",
        headers=bearer(signed_in),
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    login = await api_client.post(
        "/api/v1/auth/login", json={"email": auth_user.email, "password": PASSWORD}
    )
    assert login.status_code == 401
    await db_session.refresh(auth_user)
    assert auth_user.locked_until > datetime.now(UTC)
    assert verify_password(PASSWORD, auth_user.password_hash)


async def test_audit_constraint_failure_rolls_back_password_and_credential_revocation(
    api_client, db_session, auth_user, account_link, monkeypatch
):
    signed_in = await sign_in(api_client, auth_user)
    _, action = account_link(auth_user)
    await db_session.commit()
    original_hash = auth_user.password_hash
    user_id = auth_user.id
    real_emit = passwords.emit

    async def fail_audit(db, *args, **kwargs):
        await real_emit(db, *args, **kwargs)
        # A duplicate staged ID must roll back the credential changes.
        staged_id = await db.scalar(
            select(AuditOutbox.id).where(
                AuditOutbox.payload["action"].astext == "PASSWORD_CHANGED"
            )
        )
        assert staged_id is not None
        db.add(AuditOutbox(id=staged_id, payload={}))
        await db.flush()

    monkeypatch.setattr(passwords, "emit", fail_audit)
    response = await api_client.post(
        "/api/v1/auth/change-password",
        headers=bearer(signed_in),
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 409
    await db_session.refresh(auth_user)
    await db_session.refresh(action)
    assert auth_user.password_hash == original_hash
    assert auth_user.password_changed_at is None
    assert action.used_at is None
    persisted = (await db_session.scalars(select(AuthSession))).one()
    assert persisted.revoked_at is None
    await db_session.commit()
    await drain_batch(db_session)
    assert (
        await db_session.scalar(
            select(AuditLog).where(
                AuditLog.actor_user_id == user_id, AuditLog.action == "PASSWORD_CHANGED"
            )
        )
        is None
    )
    assert (
        await db_session.scalar(
            select(WorkflowEvent).where(WorkflowEvent.topic == "user.PASSWORD_CHANGED")
        )
        is None
    )
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(signed_in))
    ).status_code == 200
    assert (await api_client.post("/api/v1/auth/refresh")).status_code == 200
