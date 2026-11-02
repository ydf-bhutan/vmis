"""Own membership creation is authorized by its permission, not a role label."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.schemas import MembershipCreate
from app.modules.organizations.services import memberships


@pytest.mark.asyncio
async def test_membership_submission_accepts_permission_without_volunteer_role(
    monkeypatch,
):
    actor = WorkflowActor(
        uuid.uuid4(),
        frozenset({"organizations.memberships.create_own"}),
        frozenset(),
        True,
    )
    db = AsyncMock()
    db.add = Mock()
    monkeypatch.setattr(memberships, "lock_users", AsyncMock())
    monkeypatch.setattr(memberships, "active_organization", AsyncMock())
    monkeypatch.setattr(memberships, "emit", AsyncMock())

    result = await memberships.submit(
        db,
        actor,
        SimpleNamespace(organization_membership_requires_verification=True),
        MembershipCreate(organization_id=uuid.uuid4(), is_primary=False),
    )

    assert result.user_id == actor.user_id
    assert result.status == "PENDING"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_membership_submission_denies_role_without_permission():
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset({"VOLUNTEER"}), True)

    with pytest.raises(HTTPException) as error:
        await memberships.submit(
            AsyncMock(),
            actor,
            SimpleNamespace(organization_membership_requires_verification=True),
            MembershipCreate(organization_id=uuid.uuid4(), is_primary=False),
        )

    assert error.value.status_code == 403
