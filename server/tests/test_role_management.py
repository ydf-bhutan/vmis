import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.schemas import RoleCreate, RoleUpdate
from app.modules.roles.services.roles import (
    create_role,
    delete_role,
    get_role,
    set_role_status,
    update_role,
)
from app.modules.users.models import User, UserStatus


@pytest.fixture(autouse=True)
def role_assignment_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.roles.services.roles.count_role_users",
        AsyncMock(return_value={}),
    )


@pytest.mark.asyncio
async def test_create_role_with_permissions(monkeypatch: pytest.MonkeyPatch) -> None:
    permission = Permission(id=uuid.uuid4(), code="users.read", name="Read users")
    session = AsyncMock()
    session.add = lambda value: None

    async def commit() -> None:
        role = (
            session.add.call_args.args[0] if hasattr(session.add, "call_args") else None
        )
        if role is not None:
            role.id = uuid.uuid4()

    session.commit.side_effect = commit
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.roles.services.roles.get_permissions_by_ids",
        AsyncMock(return_value=[permission]),
    )
    captured: list[Role] = []
    session.add = captured.append

    async def assign_id() -> None:
        captured[0].id = uuid.uuid4()

    session.commit.side_effect = assign_id
    result = await create_role(
        session,
        RoleCreate(
            code="case_manager",
            name="Case Manager",
            permission_ids=[permission.id],
        ),
    )

    assert result.code == "CASE_MANAGER"
    assert result.permissions == ["users.read"]
    session.commit.assert_awaited_once()


def test_role_code_accepts_human_friendly_input() -> None:
    permission_id = uuid.uuid4()
    assert (
        RoleCreate(
            code="Y-VIA ", name="Y-VIA Volunteer", permission_ids=[permission_id]
        ).code
        == "Y_VIA"
    )
    assert (
        RoleCreate(name="Event Volunteer", permission_ids=[permission_id]).code
        == "EVENT_VOLUNTEER"
    )


def test_role_requires_at_least_one_permission() -> None:
    with pytest.raises(ValueError):
        RoleCreate(name="Empty Role", permission_ids=[])


@pytest.mark.asyncio
async def test_create_role_rejects_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role_duplicate",
        AsyncMock(return_value=Role(code="EXISTS", name="Exists")),
    )
    with pytest.raises(HTTPException) as error:
        await create_role(
            session,
            RoleCreate(code="exists", name="Exists", permission_ids=[uuid.uuid4()]),
        )
    assert error.value.status_code == 409
    assert error.value.detail == "Role code and name already exist"


@pytest.mark.asyncio
async def test_create_role_rejects_unknown_permission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.roles.services.roles.get_permissions_by_ids",
        AsyncMock(return_value=[]),
    )
    with pytest.raises(HTTPException) as error:
        await create_role(
            session,
            RoleCreate(code="MANAGER", name="Manager", permission_ids=[uuid.uuid4()]),
        )
    assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_update_role_replaces_permissions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old = Permission(id=uuid.uuid4(), code="users.read", name="Read users")
    new = Permission(id=uuid.uuid4(), code="users.update", name="Update users")
    role = Role(
        id=uuid.uuid4(),
        code="MANAGER",
        name="Manager",
        is_system_role=False,
        is_active=True,
    )
    role.permissions = [RolePermission(permission_id=old.id, permission=old)]
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.roles.services.roles.get_permissions_by_ids",
        AsyncMock(return_value=[new]),
    )

    result = await update_role(
        session,
        role.id,
        RoleUpdate(name="Updated manager", permission_ids=[new.id]),
    )

    assert result.name == "Updated manager"
    assert result.permissions == ["users.update"]
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_role_returns_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=None)
    )
    with pytest.raises(HTTPException) as error:
        await update_role(
            AsyncMock(), uuid.uuid4(), RoleUpdate(name="Missing", permission_ids=[])
        )
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_update_role_protects_administrator_permissions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="ADMIN",
        name="Administrator",
        is_system_role=True,
        is_active=True,
    )
    role.permissions = []
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )

    with pytest.raises(HTTPException) as error:
        await update_role(
            AsyncMock(),
            role.id,
            RoleUpdate(name="Administrator", permission_ids=[]),
        )

    assert error.value.status_code == 409
    assert error.value.detail == "The administrator role cannot be modified"


@pytest.mark.asyncio
async def test_update_role_status(monkeypatch: pytest.MonkeyPatch) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="VOLUNTEER",
        name="Volunteer",
        is_system_role=True,
        is_active=True,
    )
    role.permissions = []
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )

    result = await set_role_status(session, role.id, False)

    assert result.is_active is False
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_admin_role_cannot_be_deactivated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="ADMIN",
        name="Administrator",
        is_system_role=True,
        is_active=True,
    )
    role.permissions = []
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )

    with pytest.raises(HTTPException) as error:
        await set_role_status(AsyncMock(), role.id, False)

    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_get_role_returns_permissions(monkeypatch: pytest.MonkeyPatch) -> None:
    permission = Permission(id=uuid.uuid4(), code="users.read", name="Read users")
    role = Role(
        id=uuid.uuid4(),
        code="MANAGER",
        name="Manager",
        is_system_role=False,
        is_active=True,
    )
    role.permissions = [
        RolePermission(permission_id=permission.id, permission=permission)
    ]
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )

    result = await get_role(AsyncMock(), role.id)

    assert result.id == role.id
    assert result.permissions == ["users.read"]


@pytest.mark.asyncio
async def test_get_role_returns_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=None)
    )
    with pytest.raises(HTTPException) as error:
        await get_role(AsyncMock(), uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_delete_custom_unassigned_role(monkeypatch: pytest.MonkeyPatch) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="MANAGER",
        name="Manager",
        is_system_role=False,
        is_active=True,
    )
    role.permissions = []
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )
    monkeypatch.setattr(
        "app.modules.roles.services.roles.role_has_users",
        AsyncMock(return_value=False),
    )

    await delete_role(session, role.id)

    session.delete.assert_awaited_once_with(role)
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_role_rejects_system_role(monkeypatch: pytest.MonkeyPatch) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="VOLUNTEER",
        name="Volunteer",
        is_system_role=True,
        is_active=True,
    )
    role.permissions = []
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )

    with pytest.raises(HTTPException) as error:
        await delete_role(AsyncMock(), role.id)

    assert error.value.status_code == 409
    assert error.value.detail == "System roles cannot be deleted"


@pytest.mark.asyncio
async def test_delete_role_rejects_assigned_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="MANAGER",
        name="Manager",
        is_system_role=False,
        is_active=True,
    )
    role.permissions = []
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role", AsyncMock(return_value=role)
    )
    monkeypatch.setattr(
        "app.modules.roles.services.roles.role_has_users",
        AsyncMock(return_value=True),
    )

    with pytest.raises(HTTPException) as error:
        await delete_role(AsyncMock(), role.id)

    assert error.value.status_code == 409
    assert error.value.detail == (
        "This role cannot be deleted because it is currently assigned to one or "
        "more users. Reassign those users to another role before deleting this role."
    )


def test_role_endpoint_rejects_unauthorized_and_forbidden() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
    )
    user = User(
        id=uuid.uuid4(),
        email="user@example.com",
        username="user",
        password_hash="unused",
        status=UserStatus.ACTIVE,
    )
    session = AsyncMock()
    session.get.return_value = user
    session.scalar.return_value = None

    class EmptyScalars:
        def all(self) -> list[str]:
            return []

    session.scalars.return_value = EmptyScalars()

    async def fake_db():
        yield session

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/roles").status_code == 401
            role_id = uuid.uuid4()
            assert client.delete(f"/api/v1/roles/{role_id}").status_code == 401
            token = create_access_token(user.id, settings)
            response = client.get(
                "/api/v1/roles", headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 403
            assert response.json() == {
                "detail": "Insufficient permissions: requires roles.read"
            }
            delete_response = client.delete(
                f"/api/v1/roles/{role_id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert delete_response.status_code == 403
            assert delete_response.json() == {
                "detail": "Insufficient permissions: requires roles.delete"
            }
    finally:
        app.dependency_overrides.clear()
