import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.sdgs.models import SDG
from app.modules.sdgs.schemas import SDGCreate, SDGUpdate
from app.modules.sdgs.services.sdgs import (
    create_sdg,
    delete_sdg,
    get_sdg,
    set_sdg_status,
    update_sdg,
)
from app.modules.users.models import User, UserStatus


@pytest.mark.asyncio
async def test_create_sdg_auto_assigns_number(monkeypatch: pytest.MonkeyPatch) -> None:
    session = AsyncMock()
    captured: list[SDG] = []
    session.add = captured.append
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.get_next_sdg_number",
        AsyncMock(return_value=7),
    )
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg_by_number",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg_by_name",
        AsyncMock(return_value=None),
    )

    result = await create_sdg(
        session,
        SDGCreate(
            name=" Affordable and Clean Energy ",
            description=" Ensure access to sustainable energy. ",
        ),
    )

    assert result is captured[0]
    assert result.number == 7
    assert result.name == "Affordable and Clean Energy"
    assert result.description == "Ensure access to sustainable energy."
    assert result.is_active is True
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(result, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_create_sdg_rejects_duplicate_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg_by_number",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg_by_name",
        AsyncMock(return_value=SDG(number=1, name="Existing")),
    )
    with pytest.raises(HTTPException) as error:
        await create_sdg(AsyncMock(), SDGCreate(number=7, name="Existing"))
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_update_sdg(monkeypatch: pytest.MonkeyPatch) -> None:
    sdg = SDG(id=uuid.uuid4(), number=1, name="Old SDG", is_active=True)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg",
        AsyncMock(return_value=sdg),
    )
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg_by_number",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg_by_name",
        AsyncMock(return_value=None),
    )

    result = await update_sdg(
        session,
        sdg.id,
        SDGUpdate(name="Updated SDG", description="Updated", is_active=False),
    )

    assert result.number == 1
    assert result.name == "Updated SDG"
    assert result.description == "Updated"
    assert result.is_active is False
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(sdg, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_set_sdg_status(monkeypatch: pytest.MonkeyPatch) -> None:
    sdg = SDG(id=uuid.uuid4(), number=1, name="SDG", is_active=True)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg",
        AsyncMock(return_value=sdg),
    )

    result = await set_sdg_status(session, sdg.id, False)

    assert result.is_active is False
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(sdg, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_delete_sdg(monkeypatch: pytest.MonkeyPatch) -> None:
    sdg = SDG(id=uuid.uuid4(), number=1, name="Unused")
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg",
        AsyncMock(return_value=sdg),
    )

    await delete_sdg(session, sdg.id)

    session.delete.assert_awaited_once_with(sdg)
    session.commit.assert_awaited_once()


@pytest.mark.parametrize("number", [0, -1])
def test_sdg_number_is_validated_when_supplied(number: int) -> None:
    with pytest.raises(ValidationError):
        SDGCreate(number=number, name="Invalid")


@pytest.mark.parametrize("name", ["", "   ", "a" * 151])
def test_sdg_name_is_validated(name: str) -> None:
    with pytest.raises(ValidationError):
        SDGCreate(name=name)


@pytest.mark.asyncio
async def test_sdg_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg",
        AsyncMock(return_value=None),
    )
    with pytest.raises(HTTPException) as error:
        await get_sdg(AsyncMock(), uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_create_sdg_rejects_duplicate_number(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.sdgs.services.sdgs.find_sdg_by_number",
        AsyncMock(return_value=SDG(number=7, name="Existing")),
    )
    with pytest.raises(HTTPException) as error:
        await create_sdg(session, SDGCreate(number=7, name="New SDG"))
    assert error.value.status_code == 409
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_sdg_rolls_back_duplicate_race(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = AsyncMock()
    session.add = lambda _: None
    session.commit.side_effect = IntegrityError("INSERT", {}, Exception("duplicate"))
    for name in ("find_sdg_by_number", "find_sdg_by_name"):
        monkeypatch.setattr(
            f"app.modules.sdgs.services.sdgs.{name}",
            AsyncMock(return_value=None),
        )
    with pytest.raises(HTTPException) as error:
        await create_sdg(session, SDGCreate(number=7, name="New SDG"))
    assert error.value.status_code == 409
    session.rollback.assert_awaited_once()


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/api/v1/sdgs", None),
        ("GET", f"/api/v1/sdgs/{uuid.uuid4()}", None),
        ("POST", "/api/v1/sdgs", {"name": "New SDG"}),
        ("PUT", f"/api/v1/sdgs/{uuid.uuid4()}", {"name": "Updated SDG"}),
        ("PATCH", f"/api/v1/sdgs/{uuid.uuid4()}/status", {"is_active": False}),
        ("DELETE", f"/api/v1/sdgs/{uuid.uuid4()}", None),
    ],
)
def test_sdg_endpoints_require_permissions(
    method: str, path: str, body: dict | None
) -> None:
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
            assert client.request(method, path, json=body).status_code == 401
            token = create_access_token(user.id, settings)
            headers = {"Authorization": f"Bearer {token}"}
            assert (
                client.request(method, path, json=body, headers=headers).status_code
                == 403
            )
    finally:
        app.dependency_overrides.clear()


def test_sdg_routes_and_model_are_registered() -> None:
    paths = app.openapi()["paths"]
    assert {"get", "post"} <= set(paths["/api/v1/sdgs"])
    assert {"get", "put", "delete"} <= set(paths["/api/v1/sdgs/{sdg_id}"])
    assert "patch" in paths["/api/v1/sdgs/{sdg_id}/status"]
    assert Base.metadata.tables["sdgs"] is SDG.__table__
