import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, Response

from app.modules.coordinators.routers import assignments
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.users.routers import management
from app.modules.volunteers.routers import directory


@pytest.mark.asyncio
async def test_managed_avatar_checks_scope_before_signing(monkeypatch):
    sign = AsyncMock()
    deny = AsyncMock(side_effect=HTTPException(404, "Out of scope"))
    monkeypatch.setattr(management, "require_target", deny)
    monkeypatch.setattr(management, "avatar_download", sign)
    with pytest.raises(HTTPException) as error:
        await management.managed_user_avatar(
            uuid.uuid4(),
            Response(),
            SimpleNamespace(),
            SimpleNamespace(),
            AsyncMock(),
            SimpleNamespace(),
        )
    assert error.value.status_code == 404
    sign.assert_not_awaited()


@pytest.mark.asyncio
async def test_volunteer_avatar_checks_live_directory_scope(monkeypatch):
    sign = AsyncMock()
    monkeypatch.setattr(directory, "avatar_download", sign)
    db = AsyncMock()
    db.scalar.return_value = None
    actor = WorkflowActor(
        uuid.uuid4(), frozenset({"volunteers.read_scoped"}), frozenset(), True
    )
    with pytest.raises(HTTPException) as error:
        await directory.volunteer_avatar(
            uuid.uuid4(), Response(), actor, db, SimpleNamespace()
        )
    assert error.value.status_code == 403
    sign.assert_not_awaited()


@pytest.mark.asyncio
async def test_coordinator_avatar_requires_assignment_before_signing(monkeypatch):
    sign = AsyncMock()
    monkeypatch.setattr(assignments, "avatar_download", sign)
    db = AsyncMock()
    db.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        await assignments.coordinator_avatar(
            uuid.uuid4(), Response(), SimpleNamespace(), db, SimpleNamespace()
        )
    assert error.value.status_code == 404
    sign.assert_not_awaited()
