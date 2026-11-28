import uuid
from unittest.mock import AsyncMock

import pytest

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
