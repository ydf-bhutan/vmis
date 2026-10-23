"""Coordinator assignment scope must be checked by the backend."""

import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.coordinators.services.scope import (
    require_organization_scope,
    validate_area,
)
from app.modules.onboarding.services.common import WorkflowActor


def actor(*permissions):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), False)


@pytest.mark.asyncio
async def test_organization_scope_checks_permission_before_querying():
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await require_organization_scope(
            db, actor(), uuid.uuid4(), "organizations.memberships.read_scoped"
        )
    assert error.value.status_code == 403
    db.scalar.assert_not_awaited()


@pytest.mark.asyncio
async def test_scoped_coordinator_needs_current_assignment():
    db = AsyncMock()
    db.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        await require_organization_scope(
            db,
            actor("organizations.memberships.read_scoped"),
            uuid.uuid4(),
            "organizations.memberships.read_scoped",
        )
    assert error.value.status_code == 403
    db.scalar.assert_awaited_once()


@pytest.mark.asyncio
async def test_global_membership_manager_does_not_need_assignment():
    db = AsyncMock()
    await require_organization_scope(
        db,
        actor(
            "organizations.memberships.read_scoped", "organizations.memberships.manage"
        ),
        uuid.uuid4(),
        "organizations.memberships.read_scoped",
    )
    db.scalar.assert_not_awaited()


@pytest.mark.asyncio
async def test_area_target_must_be_active_bhutan_dzongkhag():
    db = AsyncMock()
    db.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        await validate_area(db, uuid.uuid4())
    assert error.value.status_code == 422
