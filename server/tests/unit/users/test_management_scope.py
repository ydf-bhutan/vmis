"""Tests for coordinator area scope on managed-user operations."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.users.services import management_scope as scope


def user_actor(identifier="actor"):
    return SimpleNamespace(id=identifier)


@pytest.mark.asyncio
@pytest.mark.parametrize("roles", [{"ADMIN"}, {"USER"}, set()])
async def test_area_scope_is_unrestricted_without_area_coordinator(monkeypatch, roles):
    monkeypatch.setattr(scope, "held_roles", AsyncMock(return_value=roles))
    db = AsyncMock()

    assert await scope.area_ids(db, user_actor()) is None
    assert await scope.member_ids(db, user_actor()) is None
    db.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_area_coordinator_requires_live_assignment(monkeypatch):
    monkeypatch.setattr(
        scope, "held_roles", AsyncMock(return_value={"DZONGKHAG_COORDINATOR"})
    )
    db = AsyncMock()
    db.scalars.return_value = iter(())

    with pytest.raises(HTTPException) as error:
        await scope.area_ids(db, user_actor())

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_area_coordinator_receives_assignment_and_descendant_ids(monkeypatch):
    monkeypatch.setattr(
        scope, "held_roles", AsyncMock(return_value={"DZONGKHAG_COORDINATOR"})
    )
    db = AsyncMock()
    db.scalars.return_value = iter(["area", "district"])

    assert await scope.area_ids(db, user_actor()) == ["area", "district"]


@pytest.mark.asyncio
async def test_allowed_user_ids_returns_all_users_for_unscoped_actor(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=None))
    monkeypatch.setattr(scope, "member_ids", AsyncMock(return_value=None))
    db = AsyncMock()

    assert await scope.allowed_user_ids(db, user_actor()) is None
    db.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_allowed_user_ids_filters_to_profiles_in_assigned_areas(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))
    db = AsyncMock()
    db.scalars.return_value = iter(["user-1", "user-2"])

    assert await scope.allowed_user_ids(db, user_actor()) == ["user-1", "user-2"]


@pytest.mark.asyncio
async def test_require_target_hides_user_outside_coordinator_scope(monkeypatch):
    monkeypatch.setattr(scope, "allowed_user_ids", AsyncMock(return_value=["allowed"]))
    db = AsyncMock()

    with pytest.raises(HTTPException) as error:
        await scope.require_target(db, user_actor(), "outside")

    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_require_target_forbids_admin_accounts_for_coordinator(monkeypatch):
    monkeypatch.setattr(scope, "allowed_user_ids", AsyncMock(return_value=["admin"]))
    monkeypatch.setattr(scope, "active_roles", AsyncMock(return_value={"ADMIN"}))

    with pytest.raises(HTTPException) as error:
        await scope.require_target(AsyncMock(), user_actor(), "admin")

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_require_target_allows_non_admin_inside_coordinator_scope(monkeypatch):
    monkeypatch.setattr(scope, "allowed_user_ids", AsyncMock(return_value=["target"]))
    monkeypatch.setattr(scope, "active_roles", AsyncMock(return_value={"USER"}))

    await scope.require_target(AsyncMock(), user_actor(), "target")


@pytest.mark.asyncio
async def test_require_write_allows_administrator_to_manage_any_role_and_area(
    monkeypatch,
):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=None))
    monkeypatch.setattr(scope, "member_ids", AsyncMock(return_value=None))
    await scope.require_write(
        AsyncMock(), user_actor(), SimpleNamespace(code="ADMIN"), "any-area"
    )


@pytest.mark.asyncio
async def test_require_write_rejects_location_outside_scope(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))

    with pytest.raises(HTTPException) as error:
        await scope.require_write(
            AsyncMock(), user_actor(), SimpleNamespace(code="USER"), "outside"
        )

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_require_write_rejects_privileged_roles(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))

    with pytest.raises(HTTPException) as error:
        await scope.require_write(
            AsyncMock(), user_actor(), SimpleNamespace(code="ADMIN"), "area"
        )

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_require_write_allows_user_role_in_scope(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))
    await scope.require_write(
        AsyncMock(), user_actor(), SimpleNamespace(code="USER"), "area"
    )


@pytest.mark.asyncio
async def test_require_write_validates_target_before_accepting_location(monkeypatch):
    target_check = AsyncMock(side_effect=HTTPException(404, "User not found"))
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))
    monkeypatch.setattr(scope, "require_target", target_check)

    with pytest.raises(HTTPException) as error:
        await scope.require_write(
            AsyncMock(),
            user_actor(),
            SimpleNamespace(code="USER"),
            "area",
            target="unknown",
        )

    assert error.value.status_code == 404
    target_check.assert_awaited_once()


@pytest.fixture
def cluster_coordinator(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=None))
    monkeypatch.setattr(scope, "member_ids", AsyncMock(return_value=["member"]))
    monkeypatch.setattr(scope, "active_roles", AsyncMock(return_value={"USER"}))


@pytest.mark.asyncio
async def test_cluster_coordinator_manages_only_members(cluster_coordinator):
    db, user = AsyncMock(), SimpleNamespace(code="USER")
    assert await scope.allowed_user_ids(db, user_actor()) == ["member"]
    await scope.require_write(db, user_actor(), user, "any-area", target="member")
    for role, target, status in (
        (user, "outside", 404),
        (user, None, 403),
        (SimpleNamespace(code="ADMIN"), "member", 403),
    ):
        with pytest.raises(HTTPException) as error:
            await scope.require_write(db, user_actor(), role, "any-area", target=target)
        assert error.value.status_code == status


@pytest.mark.asyncio
async def test_cluster_coordinator_without_an_assignment_sees_nobody(monkeypatch):
    monkeypatch.setattr(
        scope, "held_roles", AsyncMock(return_value={"CLUSTER_COORDINATOR"})
    )
    db = AsyncMock()
    db.scalars.return_value = iter(())
    assert await scope.allowed_user_ids(db, user_actor()) == []
