from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.volunteer_shortlists.intent import provider_criteria

PERMISSIONS = frozenset({"skills.read", "hours.read"})
pytestmark = pytest.mark.asyncio


async def test_search_replaces_catalog_skill_before_provider_call():
    db = AsyncMock()
    db.scalars.return_value = ["First Aid"]
    criteria, skill = await provider_criteria(
        db,
        "Who among our cluster coordinators knows first aid and has put in 20 or more hours?",
        PERMISSIONS,
    )
    assert skill == "First Aid"
    assert criteria == (
        "who among our cluster coordinators knows catalogskill "
        "and has put in 20 or more hours"
    )


@pytest.mark.parametrize(
    "request_text",
    [
        "Find volunteers named Dorji",
        "Find volunteers born on 2000-02-02",
        "Find volunteers with phone 17123456",
        "Find volunteers with email someone@example.org",
        "Find volunteers with at least -20 hours",
        "Find volunteers with hourvalue",
    ],
)
async def test_unapproved_input_cannot_be_forwarded(request_text):
    db = AsyncMock()
    db.scalars.return_value = []
    with pytest.raises(HTTPException) as error:
        await provider_criteria(db, request_text, PERMISSIONS)
    assert error.value.status_code == 422
