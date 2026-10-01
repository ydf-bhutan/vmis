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
from app.modules.roles.services.roles import create_role, get_role, update_role
from app.modules.users.models import User, UserStatus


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


def test_role_code_is_generated_from_name() -> None:
    role = RoleCreate(name="Event Coordinator")
    assert role.code == "EVENT_COORDINATOR"


@pytest.mark.asyncio
async def test_create_role_rejects_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.roles.services.roles.find_role_duplicate",
        AsyncMock(return_value=Role(code="EXISTS", name="Exists")),
    )
    with pytest.raises(HTTPException) as error:
        await create_role(session, RoleCreate(code="exists", name="Exists"))
    assert error.value.status_code == 409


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
            token = create_access_token(user.id, settings)
            response = client.get(
                "/api/v1/roles", headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()
