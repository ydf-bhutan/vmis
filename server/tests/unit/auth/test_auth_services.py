import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.services import auth, password_attempts
from app.modules.auth.services.security import decode_access_token, hash_refresh_token
from app.modules.users.models import UserStatus
from tests.support.factories import make_request, make_user


@pytest.mark.asyncio
async def test_login_persists_only_refresh_hash_and_resets_failed_attempts(
    monkeypatch, auth_settings, session_mock
):
    user = make_user(failed_login_attempts=3)
    lookup = AsyncMock(return_value=user)
    capture = AsyncMock()
    monkeypatch.setattr(auth, "capture", capture)
    monkeypatch.setattr(auth, "get_user_by_email_for_update", lookup)
    monkeypatch.setattr(password_attempts, "verify_password", lambda *_: True)
    access, refresh = await auth.login(
        session_mock, "PERSON@EXAMPLE.COM", "password", make_request(), auth_settings
    )
    lookup.assert_awaited_once_with(session_mock, "person@example.com")
    stored = session_mock.add.call_args.args[0]
    assert isinstance(stored, AuthSession)
    assert stored.token_hash == hash_refresh_token(refresh)
    assert stored.token_hash != refresh
    assert stored.ip_address == "127.0.0.1"
    assert stored.user_id == user.id
    assert user.failed_login_attempts == 0
    assert user.last_login_at is not None
    assert decode_access_token(access, auth_settings) == user.id
    capture.assert_awaited_once_with(
        session_mock,
        actor_user_id=user.id,
        action="SIGN_IN",
        entity_type="user",
        entity_id=user.id,
    )
    session_mock.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["missing", "pending", "inactive", "locked"])
async def test_login_does_not_issue_credentials_for_invalid_accounts(
    monkeypatch, auth_settings, session_mock, state
):
    user = None if state == "missing" else make_user()
    if state == "pending":
        user.status = UserStatus.PENDING
    elif state == "inactive":
        user.status = UserStatus.DEACTIVATED
    elif state == "locked":
        user.locked_until = datetime.now(UTC) + timedelta(minutes=10)
    monkeypatch.setattr(
        auth, "get_user_by_email_for_update", AsyncMock(return_value=user)
    )
    monkeypatch.setattr(auth, "verify_password", lambda *_: True)
    with pytest.raises(HTTPException) as error:
        await auth.login(
            session_mock,
            "person@example.com",
            "password",
            make_request(),
            auth_settings,
        )
    assert error.value.status_code == 401
    assert error.value.detail == "Invalid credentials"
    session_mock.add.assert_not_called()
    session_mock.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("attempts", [0, 4])
async def test_incorrect_password_records_attempt_and_locks_at_threshold(
    monkeypatch, auth_settings, session_mock, attempts
):
    user = make_user(failed_login_attempts=attempts)
    monkeypatch.setattr(
        auth, "get_user_by_email_for_update", AsyncMock(return_value=user)
    )
    monkeypatch.setattr(password_attempts, "verify_password", lambda *_: False)
    with pytest.raises(HTTPException) as error:
        await auth.login(
            session_mock, user.email, "incorrect", make_request(), auth_settings
        )
    assert error.value.status_code == 401
    assert user.failed_login_attempts == (0 if attempts == 4 else 1)
    assert (user.locked_until is not None) == (attempts == 4)
    session_mock.commit.assert_awaited_once()
    session_mock.add.assert_not_called()


@pytest.mark.asyncio
async def test_refresh_rotates_hash_and_issues_current_password_version(
    monkeypatch, auth_settings, session_mock
):
    user = make_user(password_changed_at=datetime.now(UTC) - timedelta(minutes=1))
    previous = "synthetic-refresh"
    record = AuthSession(
        user_id=user.id,
        token_hash=hash_refresh_token(previous),
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    lookup = AsyncMock(return_value=record)
    monkeypatch.setattr(auth, "get_refresh_session_for_update", lookup)
    monkeypatch.setattr(auth, "get_user_by_id", AsyncMock(return_value=user))
    capture = AsyncMock()
    monkeypatch.setattr(auth, "capture", capture)
    access, refresh = await auth.rotate_refresh(session_mock, previous, auth_settings)
    capture.assert_not_awaited()
    lookup.assert_awaited_once_with(session_mock, hash_refresh_token(previous))
    assert refresh != previous
    assert record.token_hash == hash_refresh_token(refresh)
    assert (
        decode_access_token(
            access,
            auth_settings,
            password_changed_at=user.password_changed_at,
            validate_password_version=True,
        )
        == user.id
    )
    session_mock.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "state", ["missing", "expired", "revoked", "user-missing", "inactive"]
)
async def test_refresh_rejects_invalid_session_or_account(
    monkeypatch, auth_settings, session_mock, state
):
    record = AuthSession(
        user_id=uuid.uuid4(),
        token_hash="a" * 64,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    user = make_user()
    if state == "expired":
        record.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    elif state == "revoked":
        record.revoked_at = datetime.now(UTC)
    elif state == "inactive":
        user.status = UserStatus.DEACTIVATED
    monkeypatch.setattr(
        auth,
        "get_refresh_session_for_update",
        AsyncMock(return_value=None if state == "missing" else record),
    )
    monkeypatch.setattr(
        auth,
        "get_user_by_id",
        AsyncMock(return_value=None if state == "user-missing" else user),
    )
    with pytest.raises(HTTPException) as error:
        await auth.rotate_refresh(session_mock, "synthetic-refresh", auth_settings)
    assert error.value.status_code == 401
    session_mock.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["active", "revoked", "missing"])
async def test_logout_revocation_is_idempotent(monkeypatch, session_mock, state):
    record = AuthSession(user_id=uuid.uuid4(), token_hash="a" * 64)
    if state == "revoked":
        record.revoked_at = datetime.now(UTC)
    monkeypatch.setattr(
        auth,
        "get_refresh_session_for_update",
        AsyncMock(return_value=None if state == "missing" else record),
    )
    capture = AsyncMock()
    monkeypatch.setattr(auth, "capture", capture)
    await auth.revoke_refresh(session_mock, "synthetic-refresh")
    assert capture.await_count == (1 if state == "active" else 0)
    assert session_mock.commit.await_count == (1 if state == "active" else 0)
    if state == "active":
        assert record.revoked_at is not None


@pytest.mark.asyncio
@pytest.mark.parametrize("purpose", ["INVITATION", "RECOVERY"])
async def test_password_setup_consumes_token_and_invalidates_other_credentials(
    monkeypatch, session_mock, purpose
):
    user = make_user(
        status=UserStatus.PENDING if purpose == "INVITATION" else UserStatus.ACTIVE
    )
    action = AccountActionToken(
        user_id=user.id,
        token_hash="a" * 64,
        purpose=purpose,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    session_mock.scalar.side_effect = [action, user]
    monkeypatch.setattr(
        auth, "get_account_action_token_for_update", AsyncMock(return_value=action)
    )
    monkeypatch.setattr(auth, "hash_password", lambda _: "new-synthetic-hash")
    notice = AsyncMock()
    monkeypatch.setattr(auth, "queue_account_notice", notice)
    capture = AsyncMock()
    monkeypatch.setattr(auth, "capture", capture)
    await auth.set_password_from_account_token(
        session_mock, "synthetic-account-token", "new-long-password"
    )
    assert user.password_hash == "new-synthetic-hash"
    assert user.status == UserStatus.ACTIVE
    assert user.password_changed_at is not None
    assert action.used_at is not None
    if purpose == "INVITATION":
        assert user.email_verified_at is not None
    # Choosing a first password is not a change to warn about.
    assert notice.await_count == (purpose == "RECOVERY")
    assert session_mock.execute.await_count == 2
    capture.assert_awaited_once_with(
        session_mock,
        actor_user_id=user.id,
        action="INVITATION_ACCEPTED" if purpose == "INVITATION" else "PASSWORD_RESET",
        entity_type="user",
        entity_id=user.id,
        changes={"sessions_revoked": True},
    )
    session_mock.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["missing", "used", "expired"])
async def test_password_setup_rejects_invalid_token_without_writes(session_mock, state):
    action = AccountActionToken(
        user_id=uuid.uuid4(),
        token_hash="a" * 64,
        purpose="RECOVERY",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    if state == "used":
        action.used_at = datetime.now(UTC)
    elif state == "expired":
        action.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session_mock.scalar.return_value = None if state == "missing" else action
    with pytest.raises(HTTPException) as error:
        await auth.set_password_from_account_token(
            session_mock, "synthetic-token", "new-long-password"
        )
    assert error.value.status_code == 400
    session_mock.execute.assert_not_awaited()
    session_mock.commit.assert_not_awaited()
