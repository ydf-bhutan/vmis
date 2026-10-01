import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.resources.models import ResourceCategory, VolunteerTerm
from app.modules.resources.schemas import (
    ResourceCategoryCreate,
    ResourceCategoryUpdate,
    VolunteerTermCreate,
    VolunteerTermUpdate,
)
from app.modules.resources.services.resource_categories import (
    create_resource_category,
    set_resource_category_status,
    update_resource_category,
)
from app.modules.resources.services.volunteer_terms import (
    create_volunteer_term,
    get_volunteer_term,
    set_volunteer_term_status,
    update_volunteer_term,
)
from app.modules.users.models import User, UserStatus


@pytest.mark.asyncio
async def test_create_volunteer_term(monkeypatch: pytest.MonkeyPatch) -> None:
    session = AsyncMock()
    captured: list[VolunteerTerm] = []
    session.add = captured.append
    monkeypatch.setattr(
        "app.modules.resources.services.volunteer_terms.find_volunteer_term_by_name",
        AsyncMock(return_value=None),
    )

    result = await create_volunteer_term(
        session,
        VolunteerTermCreate(
            name=" One-Year Volunteer Term ",
            description=" First-year membership term. ",
            duration_years=1,
        ),
    )

    assert result is captured[0]
    assert result.name == "One-Year Volunteer Term"
    assert result.description == "First-year membership term."
    assert result.duration_years == 1
    assert result.is_active is True
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_volunteer_term_rejects_duplicate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.modules.resources.services.volunteer_terms.find_volunteer_term_by_name",
        AsyncMock(return_value=VolunteerTerm(name="Existing", duration_years=1)),
    )
    with pytest.raises(HTTPException) as error:
        await create_volunteer_term(
            AsyncMock(),
            VolunteerTermCreate(name="Existing", duration_years=1),
        )
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_update_volunteer_term(monkeypatch: pytest.MonkeyPatch) -> None:
    term = VolunteerTerm(
        id=uuid.uuid4(), name="Old term", duration_years=1, is_active=True
    )
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.resources.services.volunteer_terms.find_volunteer_term",
        AsyncMock(return_value=term),
    )
    monkeypatch.setattr(
        "app.modules.resources.services.volunteer_terms.find_volunteer_term_by_name",
        AsyncMock(return_value=None),
    )

    result = await update_volunteer_term(
        session,
        term.id,
        VolunteerTermUpdate(
            name="Updated term", description="Updated", duration_years=2
        ),
    )

    assert result.name == "Updated term"
    assert result.duration_years == 2
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_volunteer_term_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.resources.services.volunteer_terms.find_volunteer_term",
        AsyncMock(return_value=None),
    )
    with pytest.raises(HTTPException) as error:
        await get_volunteer_term(AsyncMock(), uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_set_volunteer_term_status(monkeypatch: pytest.MonkeyPatch) -> None:
    term = VolunteerTerm(id=uuid.uuid4(), name="Term", duration_years=1, is_active=True)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.resources.services.volunteer_terms.find_volunteer_term",
        AsyncMock(return_value=term),
    )

    result = await set_volunteer_term_status(session, term.id, False)

    assert result.is_active is False
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_resource_category(monkeypatch: pytest.MonkeyPatch) -> None:
    session = AsyncMock()
    captured: list[ResourceCategory] = []
    session.add = captured.append
    monkeypatch.setattr(
        "app.modules.resources.services.resource_categories."
        "find_resource_category_by_name",
        AsyncMock(return_value=None),
    )

    result = await create_resource_category(
        session,
        ResourceCategoryCreate(
            name=" Policies & Guidelines ", description=" Official policies. "
        ),
    )

    assert result is captured[0]
    assert result.name == "Policies & Guidelines"
    assert result.description == "Official policies."
    assert result.is_active is True
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_resource_category(monkeypatch: pytest.MonkeyPatch) -> None:
    category = ResourceCategory(id=uuid.uuid4(), name="Old category", is_active=True)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.resources.services.resource_categories.find_resource_category",
        AsyncMock(return_value=category),
    )
    monkeypatch.setattr(
        "app.modules.resources.services.resource_categories."
        "find_resource_category_by_name",
        AsyncMock(return_value=None),
    )

    result = await update_resource_category(
        session,
        category.id,
        ResourceCategoryUpdate(
            name="Updated category", description="Updated", is_active=False
        ),
    )

    assert result.name == "Updated category"
    assert result.description == "Updated"
    assert result.is_active is False
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_set_resource_category_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    category = ResourceCategory(id=uuid.uuid4(), name="Category", is_active=True)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.resources.services.resource_categories.find_resource_category",
        AsyncMock(return_value=category),
    )

    result = await set_resource_category_status(session, category.id, False)

    assert result.is_active is False
    session.commit.assert_awaited_once()


def test_volunteer_term_duration_is_validated() -> None:
    with pytest.raises(ValidationError):
        VolunteerTermCreate(name="Invalid", duration_years=0)


def test_resource_endpoints_require_permissions() -> None:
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
            assert client.get("/api/v1/volunteer-terms").status_code == 401
            assert client.get("/api/v1/resource-categories").status_code == 401
            token = create_access_token(user.id, settings)
            headers = {"Authorization": f"Bearer {token}"}
            assert (
                client.get("/api/v1/volunteer-terms", headers=headers).status_code
                == 403
            )
            assert (
                client.get("/api/v1/resource-categories", headers=headers).status_code
                == 403
            )
    finally:
        app.dependency_overrides.clear()
