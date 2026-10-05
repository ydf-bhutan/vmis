import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from app.core.config import Settings
from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.auth import set_password_from_account_token
from app.modules.users.models import User, UserStatus
from app.modules.users.services.email import send_account_link


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": "postgresql+asyncpg://test:test@localhost/test",
        "jwt_secret_key": "test-secret-that-is-longer-than-32-characters",
        # Keep tests independent from SMTP values in the developer's .env file.
        "from_email": None,
        "smtp_host": None,
        "smtp_username": None,
        "smtp_password": None,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_smtp_email_uses_configured_transport_without_exposing_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = MagicMock()
    transport = MagicMock()
    transport.return_value.__enter__.return_value = client
    monkeypatch.setattr("app.modules.users.services.email.smtplib.SMTP", transport)

    send_account_link(
        settings(
            from_email="no-reply@example.com",
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_username="smtp-user",
            smtp_password=SecretStr("smtp-secret"),
            frontend_url="http://localhost:3000/",
        ),
        "person@example.com",
        "INVITATION",
        "one-time-token",
    )

    transport.assert_called_once_with("smtp.example.com", 587, timeout=30)
    client.starttls.assert_called_once_with()
    client.login.assert_called_once_with("smtp-user", "smtp-secret")
    message = client.send_message.call_args.args[0]
    assert (
        "http://localhost:3000/set-password?token=one-time-token"
        in message.get_content()
    )


def test_email_requires_complete_configuration() -> None:
    with pytest.raises(HTTPException) as error:
        send_account_link(
            settings(), "person@example.com", "RECOVERY", "one-time-token"
        )
    assert error.value.status_code == 503


def test_gmail_app_password_display_spaces_are_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = MagicMock()
    transport = MagicMock()
    transport.return_value.__enter__.return_value = client
    monkeypatch.setattr("app.modules.users.services.email.smtplib.SMTP", transport)

    send_account_link(
        settings(
            from_email="no-reply@example.com",
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            smtp_username="smtp-user",
            smtp_password=SecretStr("abcd efgh ijkl mnop"),
        ),
        "person@example.com",
        "RECOVERY",
        "one-time-token",
    )

    client.login.assert_called_once_with("smtp-user", "abcdefghijklmnop")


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
        await set_password_from_account_token(
            AsyncMock(), "expired-token", "a-long-new-password"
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

    await set_password_from_account_token(
        session, "valid-recovery-token", "a-long-new-password"
    )

    assert user.password_hash == "new-hash"
    assert user.status == UserStatus.ACTIVE
    assert action.used_at is not None
    session.commit.assert_awaited_once()
