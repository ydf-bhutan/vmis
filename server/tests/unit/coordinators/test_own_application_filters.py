import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.coordinators.routers import applications


@pytest.mark.asyncio
async def test_owner_filters_remain_scoped_to_authenticated_user(monkeypatch):
    owner_id = uuid.uuid4()
    actor = SimpleNamespace(user_id=owner_id)
    db, pagination = AsyncMock(), object()
    search = AsyncMock(return_value=([], {"total_items": 0}))
    monkeypatch.setattr(applications.repo, "own_application_summaries", search)
    await applications.own(
        status="PENDING",
        application_type="ORGANIZATION",
        actor=actor,
        db=db,
        pagination=pagination,
    )
    search.assert_awaited_once_with(
        db,
        pagination,
        applicant_user_id=owner_id,
        status="PENDING",
        application_type="ORGANIZATION",
    )
