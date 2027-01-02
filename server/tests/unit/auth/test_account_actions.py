import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.account_link_tokens import token_for
from app.modules.auth.services.auth import set_password_from_account_token
from app.modules.emails.models import EmailJob
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.users.models import User, UserStatus
from app.modules.users.services.management import _issue_account_link


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": "postgresql+asyncpg://test:test@localhost/test",
        "jwt_secret_key": "test-secret-that-is-longer-than-32-characters",
        # Keep tests independent from SMTP values in the developer's .env file.
        "email_from_address": None,
        "email_smtp_host": "smtp.gmail.com",
        "email_smtp_username": None,
        "email_smtp_password": None,
        "email_enabled": False,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_account_invitation_queues_only_reference_and_renders_valid_pending_user(
    monkeypatch,
):
    config = settings(
        email_from_address="no-reply@example.com", frontend_url="http://localhost:3000/"
    )
    user = User(id=uuid.uuid4(), email="person@example.com", status=UserStatus.PENDING)
    session = AsyncMock()
    captured = []
    session.add = captured.append
    enqueue = AsyncMock()
    monkeypatch.setattr(
        "app.modules.auth.services.account_links.EmailService.enqueue", enqueue
    )
    await _issue_account_link(session, user, "INVITATION", config)
    action = captured[0]
    queued = enqueue.call_args.args[0]
    assert queued.context == {"token_id": str(action.id)}
    raw = token_for(action.id, config)
    assert raw not in str(queued.model_dump())
    assert action.token_hash != raw
    session.get.side_effect = [user, action, user]
    session.execute.return_value = Mock(one_or_none=Mock(return_value=None))
    message = await render(
        session,
        EmailJob(id=uuid.uuid4(), **queued.model_dump(exclude={"urgent"})),
        config,
    )
    assert (
        f"http://localhost:3000/set-password?token={raw}"
        in message.get_body(preferencelist=("plain",)).get_content()
    )
    action.used_at = datetime.now(UTC)
    session.get.side_effect = [user, action, user]
    with pytest.raises(SuppressedEmail):
        await render(
            session,
            EmailJob(id=uuid.uuid4(), **queued.model_dump(exclude={"urgent"})),
            config,
        )


@pytest.mark.asyncio
async def test_expired_account_token_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    action = AccountActionToken(
        user_id=uuid.uuid4(),
        token_hash="a" * 64,
        purpose="RECOVERY",
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    monkeypatch.setattr(
        "app.modules.auth.services.auth.get_account_action_token_for_update",
        AsyncMock(return_value=action),
    )
    with pytest.raises(HTTPException) as error:
        session = AsyncMock()
        session.scalar.return_value = action
        await set_password_from_account_token(
            session, "expired-token", "a-long-new-password"
        )
    assert error.value.status_code == 400


@pytest.mark.asyncio
async def test_recovery_token_is_single_use_and_preserves_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = User(
        id=uuid.uuid4(),
        email="person@example.com",
        username="person",
        password_hash="old-hash",
        status=UserStatus.ACTIVE,
    )
    action = AccountActionToken(
        user_id=user.id,
        token_hash="a" * 64,
        purpose="RECOVERY",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    session = AsyncMock()
    session.scalar.side_effect = [action, user]
    monkeypatch.setattr(
        "app.modules.auth.services.auth.get_account_action_token_for_update",
        AsyncMock(return_value=action),
    )
    monkeypatch.setattr(
        "app.modules.auth.services.auth.get_user_by_id", AsyncMock(return_value=user)
    )
    monkeypatch.setattr(
        "app.modules.auth.services.auth.hash_password", lambda _: "new-hash"
    )

    notice = AsyncMock()
    monkeypatch.setattr("app.modules.auth.services.auth.queue_account_notice", notice)
    capture = AsyncMock()
    monkeypatch.setattr("app.modules.auth.services.auth.capture", capture)
    await set_password_from_account_token(
        session, "valid-recovery-token", "a-long-new-password"
    )
    capture.assert_awaited_once()
    notice.assert_awaited_once_with(session, user, "PASSWORD_CHANGED")

    assert user.password_hash == "new-hash"
    assert user.status == UserStatus.ACTIVE
    assert action.used_at is not None
    session.commit.assert_awaited_once()
