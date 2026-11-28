import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.users.models import UserStatus
from app.modules.volunteers.services import registration


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role", ["USER", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"]
)
async def test_enrollment_does_not_change_the_account_role(monkeypatch, role):
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset({role}), True)
    db = AsyncMock()
    db.add = Mock()
    user = SimpleNamespace(
        status=UserStatus.ACTIVE,
        email_verified_at=now(),
        volunteer_enrolled_at=None,
    )
    db.get.return_value = user
    emit = AsyncMock()
    monkeypatch.setattr(registration, "emit", emit)

    await registration.ensure_volunteer_access(db, actor, actor.user_id)

    assert user.volunteer_enrolled_at is not None
    assert actor.roles == {role}
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
    emit.assert_awaited_once()

    enrolled_at = user.volunteer_enrolled_at
    await registration.ensure_volunteer_access(db, actor, actor.user_id)
    assert user.volunteer_enrolled_at == enrolled_at
    emit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,verified", [(UserStatus.DEACTIVATED, True), (UserStatus.ACTIVE, False)]
)
async def test_only_active_verified_accounts_can_enroll(monkeypatch, status, verified):
    db = AsyncMock()
    user = SimpleNamespace(
        status=status,
        email_verified_at=now() if verified else None,
        volunteer_enrolled_at=None,
    )
    db.get.return_value = user
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset({"USER"}), verified)
    emit = AsyncMock()
    monkeypatch.setattr(registration, "emit", emit)

    with pytest.raises(HTTPException) as error:
        await registration.ensure_volunteer_access(db, actor, actor.user_id)

    assert error.value.status_code == 403
    assert user.volunteer_enrolled_at is None
    emit.assert_not_awaited()
