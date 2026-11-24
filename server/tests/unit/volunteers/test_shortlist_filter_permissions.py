import uuid
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, Response

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.volunteer_shortlists import routers
from app.shared import PaginationParams


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("skill_id", "min_hours", "max_hours"),
    [
        (uuid.uuid4(), None, None),
        (None, Decimal(1), None),
        (None, None, Decimal(5)),
    ],
)
async def test_sensitive_filters_require_their_permissions(
    monkeypatch, skill_id, min_hours, max_hours
):
    retrieve = AsyncMock()
    query = AsyncMock()
    monkeypatch.setattr(routers.service, "retrieve", retrieve)
    monkeypatch.setattr(routers.repo, "list_candidates", query)
    actor = WorkflowActor(
        user_id=uuid.uuid4(),
        permissions=frozenset({"volunteers.read_all"}),
        roles=frozenset(),
        email_verified=True,
    )
    with pytest.raises(HTTPException) as error:
        await routers.candidates(
            identifier=uuid.uuid4(),
            response=Response(),
            search=None,
            view="all",
            skill_id=skill_id,
            min_hours=min_hours,
            max_hours=max_hours,
            actor=actor,
            db=None,
            pagination=PaginationParams(),
        )
    assert error.value.status_code == 403
    retrieve.assert_awaited_once()
    query.assert_not_awaited()
