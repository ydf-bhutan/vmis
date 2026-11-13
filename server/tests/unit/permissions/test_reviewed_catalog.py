"""Friendly task bundles must never broaden stored atomic grants implicitly."""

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
from app.modules.permissions.catalog import CAPABILITIES, DEFINITIONS, RETIRED_CODES
from app.modules.permissions.schemas import PermissionRead
from app.modules.roles.repositories.roles import get_permissions_by_ids
from app.seeders.seed_rbac import PERMISSIONS, ROLE_PERMISSIONS


def test_every_active_permission_has_a_description_and_task_choice():
    active = {code for code, definition in DEFINITIONS.items() if definition["active"]}
    assert set(PERMISSIONS) == set(DEFINITIONS)
    assert active and CAPABILITIES
    assert len({item["id"] for item in CAPABILITIES}) == len(CAPABILITIES)
    assert {code for item in CAPABILITIES for code in item["codes"]} == active
    for item in CAPABILITIES:
        assert item["name"] and item["description"] and item["codes"]
        assert len({DEFINITIONS[code]["module"] for code in item["codes"]}) == 1, item
    for code in active:
        assert DEFINITIONS[code]["description"] and DEFINITIONS[code]["module_name"]
    for grants in ROLE_PERMISSIONS.values():
        assert not set(grants) & RETIRED_CODES


@pytest.mark.parametrize(
    "role_code",
    [
        "ADMIN",
        "APPLICANT",
        "VOLUNTEER",
        "COORDINATOR",
        "CLUSTER_COORDINATOR",
        "DZONGKHAG_COORDINATOR",
    ],
)
def test_standard_roles_initially_allow_users_to_delete_own_feedback(role_code: str):
    assert "feedback.delete_own" in ROLE_PERMISSIONS[role_code]


def test_testimonial_removal_requires_a_separate_task_choice():
    choices = {item["id"]: set(item["codes"]) for item in CAPABILITIES}
    removal = {"testimonials.withdraw_own", "testimonials.delete_own"}
    assert not choices["testimonials.submit"] & removal
    assert not choices["testimonials.review"] & removal
    assert choices["testimonials.withdraw"] == {"testimonials.withdraw_own"}
    assert choices["testimonials.delete"] == {"testimonials.delete_own"}


def test_api_metadata_is_consistent_before_database_backfill():
    stamp = datetime.now(UTC)
    permission = PermissionRead(
        id=uuid.uuid4(),
        code="skills.create",
        name="Old name",
        description=None,
        module="old",
        category="old",
        is_active=True,
        created_at=stamp,
        updated_at=stamp,
    )
    assert permission.name == DEFINITIONS[permission.code]["name"]
    assert permission.description
    assert any("skills.create" in item.codes for item in permission.capabilities)
    disabled = permission.model_copy(update={"is_active": False})
    assert PermissionRead.model_validate(disabled).is_active is False


@pytest.mark.asyncio
async def test_assignment_repository_rejects_inactive_and_retired_permission_ids():
    session = AsyncMock()
    session.scalars.return_value = SimpleNamespace(all=list)
    assert await get_permissions_by_ids(session, [uuid.uuid4()]) == []
    query = session.scalars.call_args.args[0]
    assert "permissions.is_active IS true" in str(query)
    assert RETIRED_CODES <= set(
        next(
            value
            for value in query.compile().params.values()
            if isinstance(value, (list, tuple, set, frozenset))
            and "activities.create" in value
        )
    )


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
