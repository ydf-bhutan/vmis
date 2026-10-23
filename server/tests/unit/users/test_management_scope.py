"""Tests for coordinator area scope on managed-user operations."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.users.services import management_scope as scope


def user_actor(identifier="actor"):
    return SimpleNamespace(id=identifier)


@pytest.mark.asyncio
@pytest.mark.parametrize("roles", [{"ADMIN"}, {"VOLUNTEER"}, set()])
async def test_area_scope_is_unrestricted_without_area_coordinator(monkeypatch, roles):
    monkeypatch.setattr(scope, "active_roles", AsyncMock(return_value=roles))
    db = AsyncMock()

    assert await scope.area_ids(db, user_actor()) is None
    db.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_area_coordinator_requires_live_assignment(monkeypatch):
    monkeypatch.setattr(
        scope, "active_roles", AsyncMock(return_value={"DZONGKHAG_COORDINATOR"})
    )
    db = AsyncMock()
    db.scalars.return_value = iter(())

    with pytest.raises(HTTPException) as error:
        await scope.area_ids(db, user_actor())

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_area_coordinator_receives_assignment_and_descendant_ids(monkeypatch):
    monkeypatch.setattr(
        scope, "active_roles", AsyncMock(return_value={"DZONGKHAG_COORDINATOR"})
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
async def test_require_target_forbids_admin_accounts_for_coordinator(monkeypatch):
    monkeypatch.setattr(scope, "allowed_user_ids", AsyncMock(return_value=["admin"]))
    monkeypatch.setattr(scope, "active_roles", AsyncMock(return_value={"ADMIN"}))

    with pytest.raises(HTTPException) as error:
        await scope.require_target(AsyncMock(), user_actor(), "admin")

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_require_target_allows_non_admin_inside_coordinator_scope(monkeypatch):
    monkeypatch.setattr(scope, "allowed_user_ids", AsyncMock(return_value=["target"]))
    monkeypatch.setattr(scope, "active_roles", AsyncMock(return_value={"VOLUNTEER"}))

    await scope.require_target(AsyncMock(), user_actor(), "target")


@pytest.mark.asyncio
async def test_require_write_allows_administrator_to_manage_any_role_and_area(
    monkeypatch,
):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=None))
    await scope.require_write(
        AsyncMock(), user_actor(), SimpleNamespace(code="ADMIN"), "any-area"
    )


@pytest.mark.asyncio
async def test_require_write_rejects_location_outside_scope(monkeypatch):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))

    with pytest.raises(HTTPException) as error:
        await scope.require_write(
            AsyncMock(), user_actor(), SimpleNamespace(code="VOLUNTEER"), "outside"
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
@pytest.mark.parametrize("role", ["VOLUNTEER", "APPLICANT"])
async def test_require_write_allows_permitted_role_in_scope(monkeypatch, role):
    monkeypatch.setattr(scope, "area_ids", AsyncMock(return_value=["area"]))
    await scope.require_write(
        AsyncMock(), user_actor(), SimpleNamespace(code=role), "area"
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
            SimpleNamespace(code="VOLUNTEER"),
            "area",
            target="unknown",
        )

    assert error.value.status_code == 404
    target_check.assert_awaited_once()
