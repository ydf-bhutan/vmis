from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.modules.auth.services.security import create_access_token
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import UserStatus
from tests.support.factories import make_user


@pytest.mark.asyncio
@pytest.mark.parametrize("token", [None, "malformed.jwt.token"])
async def test_bearer_authentication_rejects_absent_or_invalid_credentials(
    auth_settings, session_mock, token
):
    credentials = (
        HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        if token
        else None
    )
    with pytest.raises(HTTPException) as error:
        await get_current_user(credentials, session_mock, auth_settings)
    assert error.value.status_code == 401
    session_mock.get.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["active", "missing", "inactive", "password-changed"])
async def test_bearer_authentication_rechecks_current_identity(
    auth_settings, session_mock, state
):
    user = make_user()
    token = create_access_token(user.id, auth_settings)
    if state == "inactive":
        user.status = UserStatus.DEACTIVATED
    elif state == "password-changed":
        user.password_changed_at = datetime.now(UTC) - timedelta(seconds=1)
    session_mock.get.return_value = None if state == "missing" else user
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    if state == "active":
        assert await get_current_user(credentials, session_mock, auth_settings) is user
    else:
        with pytest.raises(HTTPException) as error:
            await get_current_user(credentials, session_mock, auth_settings)
        assert error.value.status_code == 401
