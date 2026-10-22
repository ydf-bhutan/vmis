from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.auth.schemas.auth import ChangePasswordRequest
from app.modules.auth.services import passwords
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.users.models import UserStatus
from tests.support.factories import make_user


@pytest.fixture
def password_change(monkeypatch, session_mock):
    user = make_user()
    actor = WorkflowActor(user.id, frozenset(), frozenset(), True)
    session_mock.scalar.return_value = user
    monkeypatch.setattr(passwords, "verify_password", lambda *_: True)
    monkeypatch.setattr(passwords, "hash_password", lambda _: "new-synthetic-hash")
    emit = AsyncMock()
    monkeypatch.setattr(passwords, "emit", emit)
    return user, actor, emit


@pytest.mark.asyncio
async def test_password_change_revokes_credentials_and_emits_no_secrets(
    session_mock, password_change
):
    user, actor, emit = password_change
    data = ChangePasswordRequest(
        current_password="old-password", new_password="new-long-password"
    )
    await passwords.change_password(session_mock, actor, data)
    assert user.password_hash == "new-synthetic-hash"
    assert user.password_changed_at is not None
    assert session_mock.execute.await_count == 2
    assert emit.await_args.kwargs["data"] == {
        "fields": ["password"],
        "sessions_revoked": True,
    }
    session_mock.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["missing", "inactive", "deleted"])
async def test_password_change_rechecks_identity(session_mock, password_change, state):
    user, actor, emit = password_change
    if state == "missing":
        session_mock.scalar.return_value = None
    elif state == "inactive":
        user.status = UserStatus.DEACTIVATED
    else:
        user.deleted_at = datetime.now(UTC)
    with pytest.raises(HTTPException) as error:
        await passwords.change_password(
            session_mock,
            actor,
            ChangePasswordRequest(
                current_password="old", new_password="long-new-password"
            ),
        )
    assert error.value.status_code == 401
    session_mock.execute.assert_not_awaited()
    emit.assert_not_awaited()


@pytest.mark.asyncio
async def test_password_change_respects_shared_lockout(session_mock, password_change):
    user, actor, _ = password_change
    user.locked_until = datetime.now(UTC) + timedelta(minutes=10)
    with pytest.raises(HTTPException) as error:
        await passwords.change_password(
            session_mock,
            actor,
            ChangePasswordRequest(
                current_password="old", new_password="long-new-password"
            ),
        )
    assert error.value.status_code == 429
    assert int(error.value.headers["Retry-After"]) > 0
    session_mock.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_incorrect_current_password_records_shared_lockout(
    monkeypatch, session_mock, password_change
):
    user, actor, emit = password_change
    user.failed_login_attempts = 4
    monkeypatch.setattr(passwords, "verify_password", lambda *_: False)
    with pytest.raises(HTTPException) as error:
        await passwords.change_password(
            session_mock,
            actor,
            ChangePasswordRequest(
                current_password="incorrect", new_password="long-new-password"
            ),
        )
    assert error.value.status_code == 400
    assert user.locked_until is not None
    assert user.failed_login_attempts == 0
    session_mock.commit.assert_awaited_once()
    session_mock.execute.assert_not_awaited()
    emit.assert_not_awaited()


@pytest.mark.asyncio
async def test_password_change_rejects_reusing_current_password(
    session_mock, password_change
):
    _, actor, _ = password_change
    with pytest.raises(HTTPException) as error:
        await passwords.change_password(
            session_mock,
            actor,
            ChangePasswordRequest(
                current_password="same-long-password", new_password="same-long-password"
            ),
        )
    assert error.value.status_code == 400
    session_mock.execute.assert_not_awaited()
    session_mock.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_password_change_rolls_back_on_revocation_failure(
    session_mock, password_change
):
    _, actor, emit = password_change
    session_mock.execute.side_effect = RuntimeError("synthetic database failure")
    with pytest.raises(RuntimeError, match="synthetic database failure"):
        await passwords.change_password(
            session_mock,
            actor,
            ChangePasswordRequest(
                current_password="old", new_password="long-new-password"
            ),
        )
    session_mock.rollback.assert_awaited_once()
    session_mock.commit.assert_not_awaited()
    emit.assert_not_awaited()
