from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.modules.auth.services.verification_session import (
    create_verification_session,
    get_verification_actor,
    verification_intent,
)
from app.modules.users.models import UserStatus
from tests.support.factories import make_user


def credentials(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


@pytest.mark.asyncio
async def test_password_proven_session_accepts_active_user_and_locks_user_row(settings):
    user = make_user(password_changed_at=datetime(2026, 1, 1, tzinfo=UTC))
    db = AsyncMock()
    db.get.return_value = user
    token = create_verification_session(user, settings, "cluster")

    actor = await get_verification_actor(credentials(token), db, settings)

    assert actor.user_id == user.id
    assert actor.permissions == frozenset()
    assert actor.roles == frozenset()
    assert actor.email_verified is True
    db.get.assert_awaited_once_with(
        type(user), user.id, with_for_update=True, populate_existing=True
    )
    assert verification_intent(token, settings) == "cluster"


@pytest.mark.parametrize(
    "user_changes",
    [
        {"missing": True},
        {"status": UserStatus.SUSPENDED},
        {"status": UserStatus.DEACTIVATED, "deleted_at": datetime.now(UTC)},
        {"auth_version": 1},
        {"email": "changed@example.com"},
        {"password_changed_at": datetime(2026, 1, 2, tzinfo=UTC)},
    ],
    ids=[
        "missing-user",
        "suspended",
        "deleted",
        "credential-version",
        "email",
        "password",
    ],
)
@pytest.mark.asyncio
async def test_password_proven_session_rejects_stale_or_ineligible_user(
    settings, user_changes
):
    user = make_user(password_changed_at=datetime(2026, 1, 1, tzinfo=UTC))
    db = AsyncMock()
    db.get.return_value = None if user_changes.get("missing", False) else user
    token = create_verification_session(user, settings)
    for name, value in user_changes.items():
        if name == "missing":
            continue
        setattr(user, name, value)

    with pytest.raises(HTTPException) as error:
        await get_verification_actor(credentials(token), db, settings)

    assert error.value.status_code == 401


@pytest.mark.asyncio
async def test_verification_actor_requires_credential_and_rejects_wrong_type(settings):
    db = AsyncMock()
    with pytest.raises(HTTPException) as missing:
        await get_verification_actor(None, db, settings)
    assert missing.value.status_code == 401

    wrong_type = jwt.encode(
        {
            "sub": "not-used",
            "typ": "refresh",
            "iss": settings.jwt_issuer,
            "iat": datetime.now(UTC).timestamp(),
            "exp": datetime.now(UTC) + timedelta(minutes=1),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as invalid:
        await get_verification_actor(credentials(wrong_type), db, settings)
    assert invalid.value.status_code == 401
    db.get.assert_not_awaited()


@pytest.mark.asyncio
async def test_regular_access_token_uses_standard_identity_validation(
    settings, monkeypatch
):
    from app.modules.auth.services import verification_session
    from app.modules.auth.services.security import create_access_token

    user = make_user()
    db = AsyncMock()
    current_user = AsyncMock(return_value=user)
    monkeypatch.setattr(verification_session, "get_current_user", current_user)

    actor = await get_verification_actor(
        credentials(create_access_token(user.id, settings)), db, settings
    )

    assert actor.user_id == user.id
    current_user.assert_awaited_once()
    db.get.assert_not_awaited()


def test_verification_intent_defaults_and_rejects_unknown_claim(settings):
    user = make_user()
    volunteer = create_verification_session(user, settings, "volunteer")
    unknown = create_verification_session(user, settings, "not-a-registration-intent")

    assert verification_intent(volunteer, settings) == "volunteer"
    assert verification_intent(unknown, settings) == "volunteer"
