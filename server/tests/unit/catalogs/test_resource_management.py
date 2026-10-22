import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.resource_categories.models import ResourceCategory
from app.modules.resource_categories.schemas import (
    ResourceCategoryCreate,
    ResourceCategoryUpdate,
)
from app.modules.resource_categories.services.resource_categories import (
    create_resource_category,
    delete_resource_category,
    set_resource_category_status,
    update_resource_category,
)
from app.modules.volunteer_terms.models import VolunteerTerm
from app.modules.volunteer_terms.schemas import VolunteerTermCreate, VolunteerTermUpdate
from app.modules.volunteer_terms.services.volunteer_terms import (
    create_volunteer_term,
    delete_volunteer_term,
    get_volunteer_term,
    set_volunteer_term_status,
    update_volunteer_term,
)


@pytest.mark.asyncio
async def test_create_volunteer_term(monkeypatch: pytest.MonkeyPatch) -> None:
    session = AsyncMock()
    captured: list[VolunteerTerm] = []
    session.add = captured.append
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term_by_name",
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
    session.refresh.assert_awaited_once_with(result, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_create_volunteer_term_rejects_duplicate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term_by_name",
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
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term",
        AsyncMock(return_value=term),
    )
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term_by_name",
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
    session.refresh.assert_awaited_once_with(term, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_volunteer_term_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term",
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
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term",
        AsyncMock(return_value=term),
    )

    result = await set_volunteer_term_status(session, term.id, False)

    assert result.is_active is False
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(term, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_delete_unused_volunteer_term(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    term = VolunteerTerm(id=uuid.uuid4(), name="Unused", duration_years=1)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term",
        AsyncMock(return_value=term),
    )
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.volunteer_term_has_users",
        AsyncMock(return_value=False),
    )

    await delete_volunteer_term(session, term.id)

    session.delete.assert_awaited_once_with(term)
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_used_volunteer_term_is_blocked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    term = VolunteerTerm(id=uuid.uuid4(), name="In use", duration_years=1)
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.find_volunteer_term",
        AsyncMock(return_value=term),
    )
    monkeypatch.setattr(
        "app.modules.volunteer_terms.services.volunteer_terms.volunteer_term_has_users",
        AsyncMock(return_value=True),
    )

    with pytest.raises(HTTPException) as error:
        await delete_volunteer_term(AsyncMock(), term.id)

    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_create_resource_category(monkeypatch: pytest.MonkeyPatch) -> None:
    session = AsyncMock()
    captured: list[ResourceCategory] = []
    session.add = captured.append
    monkeypatch.setattr(
        "app.modules.resource_categories.services.resource_categories."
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
    session.refresh.assert_awaited_once_with(result, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_update_resource_category(monkeypatch: pytest.MonkeyPatch) -> None:
    category = ResourceCategory(id=uuid.uuid4(), name="Old category", is_active=True)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.resource_categories.services.resource_categories.find_resource_category",
        AsyncMock(return_value=category),
    )
    monkeypatch.setattr(
        "app.modules.resource_categories.services.resource_categories."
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
    session.refresh.assert_awaited_once_with(category, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_set_resource_category_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    category = ResourceCategory(id=uuid.uuid4(), name="Category", is_active=True)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.resource_categories.services.resource_categories.find_resource_category",
        AsyncMock(return_value=category),
    )

    result = await set_resource_category_status(session, category.id, False)

    assert result.is_active is False
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(category, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_delete_resource_category(monkeypatch: pytest.MonkeyPatch) -> None:
    category = ResourceCategory(id=uuid.uuid4(), name="Unused")
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.resource_categories.services.resource_categories.find_resource_category",
        AsyncMock(return_value=category),
    )

    await delete_resource_category(session, category.id)

    session.delete.assert_awaited_once_with(category)
    session.commit.assert_awaited_once()


def test_volunteer_term_duration_is_validated() -> None:
    with pytest.raises(ValidationError):
        VolunteerTermCreate(name="Invalid", duration_years=0)
