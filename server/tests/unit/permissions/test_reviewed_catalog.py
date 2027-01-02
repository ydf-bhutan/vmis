"""The assignable permission catalog and the operations it authorizes."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    require_any_file_permission,
    require_file_permission,
)
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
    require_any_actor_permission,
)
from app.modules.permissions.catalog import (
    DEFINITIONS,
    GROUP_OPERATIONS,
    PERMISSION_GROUPS,
    PERMISSION_ORDER,
    RETIRED_CODES,
    effective_permissions,
    exceeds,
)
from app.modules.permissions.schemas import PermissionRead
from app.modules.roles.defaults import DEFAULT_GRANTS
from app.modules.roles.repositories.roles import get_permissions_by_ids
from app.seeders.seed_rbac import PERMISSIONS, ROLE_PERMISSIONS


def test_finalization_belongs_to_attendance_without_cancel_or_delete():
    assert "events.archive" in GROUP_OPERATIONS["events.run"]
    assert not {"events.cancel", "events.delete"} & GROUP_OPERATIONS["events.run"]
    for role in ("CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"):
        grants = effective_permissions(DEFAULT_GRANTS[role])
        assert {"events.archive", "checkins.record", "hours.verify"} <= grants
        assert not {"events.cancel", "events.delete", "events.manage_all"} & grants
    assert "events.archive" not in effective_permissions(DEFAULT_GRANTS["VOLUNTEER"])


def test_catalog_defines_grants_and_covers_supported_operations():
    assert set(PERMISSIONS) == set(GROUP_OPERATIONS)
    assert set().union(*GROUP_OPERATIONS.values()) == DEFINITIONS.keys() - RETIRED_CODES
    assert all(GROUP_OPERATIONS.values())


@pytest.mark.parametrize("code", PERMISSION_GROUPS)
def test_editor_metadata_replaces_stored_labels(code: str):
    """Some codes are also operations, whose own category must not be shown."""
    now = datetime.now(UTC)
    group = PERMISSION_GROUPS[code]
    read = PermissionRead(
        id=uuid.uuid4(),
        code=code,
        name="Old name",
        description="Old name",
        category="Old category",
        module="old",
        is_active=True,
        updated_at=now,
        created_at=now,
    )
    assert (read.category, read.name, read.description) == group[:3]
    assert read.risk == ("sensitive" if group.sensitive else "standard")
    assert read.sort_order == PERMISSION_ORDER[code]
    assert read.description and read.description != read.name


def test_people_may_pass_on_only_what_they_can_do_themselves():
    held = effective_permissions({"accounts.administer"})
    # A narrower permission is fine, even though its own code is not held.
    assert not exceeds({"accounts.view"}, held)
    assert exceeds({"accounts.remove"}, held)
    assert exceeds({"accounts.view", "unknown"}, held)


def test_staff_without_own_skills_still_manage_people_who_have_them():
    admin = effective_permissions(DEFAULT_GRANTS["ADMIN"])
    assert "portfolio_records.manage_own" not in admin
    assert {"portfolio_records.review_all", "profile.update"} <= admin
    for role in ("USER", "VOLUNTEER"):
        assert "portfolio_records.manage_own" in effective_permissions(
            DEFAULT_GRANTS[role]
        )
        assert not exceeds(DEFAULT_GRANTS[role], admin)


@pytest.mark.parametrize("role_code", DEFAULT_GRANTS)
def test_system_roles_keep_basic_participation_permissions(role_code: str):
    permissions = effective_permissions(ROLE_PERMISSIONS[role_code])
    assert {
        "feedback.delete_own",
        "profile.read",
    } <= permissions
    assert ("registrations.create" in permissions) == (role_code != "USER")


def test_scoped_permissions_do_not_imply_system_wide_access():
    permissions = effective_permissions(DEFAULT_GRANTS["CLUSTER_COORDINATOR"])
    assert {"volunteers.read_scoped", "events.publish", "files.view_own"} <= permissions
    assert (
        not {"volunteers.read_all", "events.manage_all", "files.view_all"} & permissions
    )


@pytest.mark.asyncio
async def test_assignment_repository_rejects_inactive_and_retired_permission_ids():
    session = AsyncMock()
    session.scalars.return_value = SimpleNamespace(all=list)
    assert await get_permissions_by_ids(session, [uuid.uuid4()]) == []
    query = session.scalars.call_args.args[0]
    assert "permissions.is_active IS true" in str(query)
    groups = next(
        value for value in query.compile().params.values() if "personal.use" in value
    )
    assert set(groups) == set(PERMISSIONS)
    assert not RETIRED_CODES.intersection(groups)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "factory,actor",
    [
        (
            require_actor_permission,
            WorkflowActor(uuid.uuid4(), frozenset(), frozenset(), True),
        ),
        (require_file_permission, FileActor(uuid.uuid4(), frozenset())),
    ],
)
async def test_actor_route_guards_reject_missing_permissions(factory, actor):
    with pytest.raises(HTTPException) as error:
        await factory("skills.create")(actor)
    assert error.value.status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize("code", ["volunteers.read_all", "volunteers.read_scoped"])
async def test_scoped_alternatives_preserve_each_individual_grant(code):
    actor = WorkflowActor(uuid.uuid4(), frozenset({code}), frozenset(), True)
    assert (
        await require_any_actor_permission(
            "volunteers.read_all", "volunteers.read_scoped"
        )(actor)
        is actor
    )
    assert (
        await require_any_file_permission(
            "volunteers.read_all", "volunteers.read_scoped"
        )(actor)
        is actor
    )
