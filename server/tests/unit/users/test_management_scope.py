"""Tests for permission-based global access and coordinator area scope."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.users.services import management_scope as scope


def user_actor(identifier="actor"):
    return SimpleNamespace(id=identifier)


@pytest.mark.asyncio
async def test_global_user_permission_bypasses_area_assignment(monkeypatch):
    monkeypatch.setattr(
        scope,
        "get_user_permission_codes",
        AsyncMock(return_value={"users.manage_all"}),
    )
    db = AsyncMock()

    assert await scope.area_ids(db, user_actor()) is None
    db.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_permissioned_scoped_user_requires_live_area_assignment(monkeypatch):
    monkeypatch.setattr(
        scope, "get_user_permission_codes", AsyncMock(return_value={"users.read"})
    )
    db = AsyncMock()
    db.scalars.return_value = iter(())

    with pytest.raises(HTTPException) as error:
        await scope.area_ids(db, user_actor())

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_assigned_user_receives_area_and_descendant_ids(monkeypatch):
    monkeypatch.setattr(
        scope, "get_user_permission_codes", AsyncMock(return_value=set())
    )
    db = AsyncMock()
    db.scalars.return_value = iter(["area", "district"])

    assert await scope.area_ids(db, user_actor()) == ["area", "district"]


@pytest.mark.asyncio
async def test_allowed_user_ids_returns_all_users_for_unscoped_actor(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=None))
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
async def test_require_target_forbids_system_wide_accounts(monkeypatch):
    monkeypatch.setattr(scope, "allowed_user_ids", AsyncMock(return_value=["target"]))
    monkeypatch.setattr(
        scope,
        "get_user_permission_codes",
        AsyncMock(return_value={"users.manage_all"}),
    )

    with pytest.raises(HTTPException) as error:
        await scope.require_target(AsyncMock(), user_actor(), "target")

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_require_target_allows_user_without_global_permission(monkeypatch):
    monkeypatch.setattr(scope, "allowed_user_ids", AsyncMock(return_value=["target"]))
    monkeypatch.setattr(
        scope, "get_user_permission_codes", AsyncMock(return_value={"profile.read"})
    )

    await scope.require_target(AsyncMock(), user_actor(), "target")


@pytest.mark.asyncio
async def test_require_write_allows_global_user_manager(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=None))
    await scope.require_write(
        AsyncMock(), user_actor(), SimpleNamespace(id="admin-role"), "any-area"
    )


@pytest.mark.asyncio
async def test_require_write_rejects_location_outside_scope(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))

    with pytest.raises(HTTPException) as error:
        await scope.require_write(AsyncMock(), user_actor(), None, "outside")

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_require_write_rejects_role_with_privileged_permissions(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))
    db = AsyncMock()
    db.scalars.return_value = iter(["roles.assign"])

    with pytest.raises(HTTPException) as error:
        await scope.require_write(
            db, user_actor(), SimpleNamespace(id="privileged-role"), "area"
        )

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_require_write_allows_role_without_privileged_permissions(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))
    db = AsyncMock()
    db.scalars.return_value = iter(["profile.read"])

    await scope.require_write(
        db, user_actor(), SimpleNamespace(id="volunteer-role"), "area"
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
            None,
            "area",
            target="unknown",
        )

    assert error.value.status_code == 404
    target_check.assert_awaited_once()
