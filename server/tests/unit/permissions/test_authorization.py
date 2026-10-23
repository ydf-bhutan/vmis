"""Permission dependencies recheck grants for every request."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.permissions.services import authorization


@pytest.mark.asyncio
@pytest.mark.parametrize("grants,allowed", [({"events.read"}, True), (set(), False)])
async def test_has_permission_uses_current_grants(monkeypatch, grants, allowed):
    db = AsyncMock()
    user_id = uuid.uuid4()
    load_grants = AsyncMock(return_value=grants)
    monkeypatch.setattr(authorization, "get_user_permission_codes", load_grants)

    assert await authorization.has_permission(db, user_id, "events.read") is allowed
    load_grants.assert_awaited_once_with(db, user_id)


@pytest.mark.asyncio
async def test_permission_dependency_rejects_missing_grant(monkeypatch):
    db = AsyncMock()
    user = SimpleNamespace(id=uuid.uuid4())
    check = AsyncMock(return_value=False)
    monkeypatch.setattr(authorization, "has_permission", check)

    with pytest.raises(HTTPException) as error:
        await authorization.require_permission("events.approve")(user, db)

    assert error.value.status_code == 403
    assert "events.approve" in error.value.detail
    check.assert_awaited_once_with(db, user.id, "events.approve")


@pytest.mark.asyncio
async def test_permission_dependency_returns_authorized_user(monkeypatch):
    db = AsyncMock()
    user = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setattr(authorization, "has_permission", AsyncMock(return_value=True))

    assert await authorization.require_permission("events.approve")(user, db) is user
