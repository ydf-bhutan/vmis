import base64

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from app.core.config import Settings
from app.modules.auth.services.mfa import consume_factor, digest, matching_step, otp

SECRET = base64.b32encode(b"12345678901234567890").decode()


def test_totp_rfc6238_vector_window_and_replay():
    assert otp(SECRET, 1) == "287082"
    assert matching_step(SECRET, "287082", -1, 59) == 1
    assert matching_step(SECRET, "287082", 1, 59) is None
    assert matching_step(SECRET, "287082", -1, 121) is None


def test_recovery_code_is_consumed_once():
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="synthetic-test-secret-for-authenticator",
    )
    key = Fernet.generate_key()
    settings.mfa_encryption_keys = SecretStr(key.decode())
    state = {
        "secret": Fernet(key).encrypt(SECRET.encode()).decode(),
        "recovery": [digest("DEADBEEF")],
    }
    assert consume_factor(state, "dead-beef", settings, 59)
    assert not consume_factor(state, "dead-beef", settings, 59)


@pytest.mark.asyncio
async def test_challenge_attempt_budget_survives_request_boundaries(monkeypatch):
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock
    from uuid import uuid4

    from fastapi import HTTPException

    from app.modules.auth.services import mfa
    from app.modules.users.models import User, UserStatus

    key = Fernet.generate_key()
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="synthetic-test-secret-for-authenticator",
        mfa_encryption_keys=SecretStr(key.decode()),
    )
    user = User(
        id=uuid4(),
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
        password_hash="synthetic",
        auth_version=1,
        authenticator={"secret": Fernet(key).encrypt(SECRET.encode()).decode()},
    )
    db = AsyncMock()
    db.scalar.return_value = user
    monkeypatch.setattr(mfa.time, "time", lambda: 3000)
    ticket = mfa.issue_challenge(user, settings)
    for status in [400, 400, 400, 400, 429]:
        with pytest.raises(HTTPException) as error:
            await mfa.verify_challenge(db, ticket, "invalid", settings)
        assert error.value.status_code == status
    assert db.commit.await_count == 5
    with pytest.raises(HTTPException) as error:
        mfa.issue_challenge(user, settings)
    assert error.value.status_code == 429
