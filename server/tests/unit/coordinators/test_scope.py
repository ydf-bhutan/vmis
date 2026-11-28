"""Coordinator assignment scope must be checked by the backend."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.modules.coordinators.services.scope import (
    managed_organization_scope,
    membership_scope,
    require_managed_organization,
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


def test_membership_scope_includes_live_dzongkhag_hierarchy_when_coordinator_routing_enabled():
    condition = membership_scope(
        actor("organizations.memberships.read_scoped"),
        SimpleNamespace(onboarding_review_destination="COORDINATOR"),
    )
    sql = str(condition.compile(dialect=postgresql.dialect()))
    assert "administrative_area_coordinator_assignments" in sql
    assert "organization_coordinator_assignments" in sql
    assert "WITH RECURSIVE" in sql


def test_admin_review_routing_still_blocks_scoped_membership_access():
    condition = membership_scope(
        actor("organizations.memberships.read_scoped"),
        SimpleNamespace(onboarding_review_destination="ADMIN"),
    )
    assert (
        str(
            condition.compile(
                dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
            )
        )
        == "false"
    )


@pytest.mark.asyncio
async def test_scoped_organization_edit_requires_permission_and_live_assignment():
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await require_managed_organization(db, actor(), uuid.uuid4(), write=True)
    assert error.value.status_code == 403
    db.scalar.assert_not_awaited()
    db.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        await require_managed_organization(
            db, actor("organizations.update_scoped"), uuid.uuid4(), write=True
        )
    assert error.value.status_code == 404


def test_organization_scope_checks_both_assignment_types_and_active_state():
    sql = str(
        managed_organization_scope(uuid.uuid4()).compile(dialect=postgresql.dialect())
    )
    assert "organization_coordinator_assignments" in sql
    assert "administrative_area_coordinator_assignments" in sql
    assert "organizations.status" in sql
