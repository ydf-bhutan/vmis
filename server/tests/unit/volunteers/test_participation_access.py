import uuid
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.roles.models import UserRole
from app.modules.volunteers.services import registration


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "coordinator", ["CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"]
)
async def test_participation_grant_is_additive_and_part_of_callers_transaction(
    monkeypatch, coordinator
):
    user_id, role_id = uuid.uuid4(), uuid.uuid4()
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset({coordinator}), True)
    db = AsyncMock()
    db.add = Mock()
    db.scalar.return_value = SimpleNamespace(id=role_id)
    db.get.return_value = None
    emit = AsyncMock()
    monkeypatch.setattr(registration, "emit", emit)
    await registration.ensure_volunteer_access(db, actor, user_id)
    granted = db.add.call_args.args[0]
    assert isinstance(granted, UserRole)
    assert (granted.user_id, granted.role_id, granted.assigned_by_user_id) == (
        user_id,
        role_id,
        actor.user_id,
    )
    emit.assert_awaited_once()
    db.commit.assert_not_awaited()
    db.delete.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "expires", [None, now() - timedelta(days=1), now() + timedelta(days=1)]
)
async def test_appointment_never_renews_or_duplicates_an_existing_volunteer_grant(
    expires,
):
    relation = SimpleNamespace(expires_at=expires)
    db = AsyncMock()
    db.add = Mock()
    db.scalar.return_value = SimpleNamespace(id=uuid.uuid4())
    db.get.return_value = relation
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset(), True)
    await registration.ensure_volunteer_access(db, actor, uuid.uuid4())
    assert relation.expires_at == expires
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_self_enrollment_cannot_bypass_explicit_volunteer_expiry():
    db = AsyncMock()
    db.scalar.return_value = SimpleNamespace(id=uuid.uuid4())
    db.get.return_value = SimpleNamespace(expires_at=now() - timedelta(days=1))
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset(), True)
    with pytest.raises(HTTPException) as error:
        await registration.ensure_volunteer_access(
            db, actor, actor.user_id, reject_expired=True
        )
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_unavailable_participation_role_fails_before_any_grant():
    db = AsyncMock()
    db.add = Mock()
    db.scalar.return_value = None
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset(), True)
    with pytest.raises(HTTPException) as error:
        await registration.ensure_volunteer_access(db, actor, uuid.uuid4())
    assert error.value.status_code == 503
    db.add.assert_not_called()
