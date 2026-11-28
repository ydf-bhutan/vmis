"""Organization request review policy without a live database."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.services.registration import review_scope


def actor(*permissions):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), False)


@pytest.mark.asyncio
async def test_area_reviewer_cannot_review_when_area_policy_is_disabled():
    db = AsyncMock()
    row = SimpleNamespace(
        id=uuid.uuid4(), location_id=uuid.uuid4(), applicant_user_id=uuid.uuid4()
    )
    db.scalar.return_value = True
    settings = get_settings().model_copy(
        update={"onboarding_area_can_review_organizations": False}
    )
    with pytest.raises(HTTPException) as error:
        await review_scope(
            db,
            actor("organizations.requests.approve"),
            settings,
            row,
            "organizations.requests.approve",
        )
    assert error.value.status_code == 403
    db.scalar.assert_awaited_once()


@pytest.mark.asyncio
async def test_area_reviewer_needs_request_inside_current_assignment():
    db = AsyncMock()
    db.scalar.side_effect = [True, None]
    row = SimpleNamespace(
        id=uuid.uuid4(), location_id=uuid.uuid4(), applicant_user_id=uuid.uuid4()
    )
    settings = get_settings().model_copy(
        update={"onboarding_area_can_review_organizations": True}
    )
    with pytest.raises(HTTPException) as error:
        await review_scope(
            db,
            actor("organizations.requests.approve"),
            settings,
            row,
            "organizations.requests.approve",
        )
    assert error.value.status_code == 403
    assert db.scalar.await_count == 2


@pytest.mark.asyncio
async def test_review_permission_allows_authorized_administrator():
    db = AsyncMock()
    row = SimpleNamespace(
        id=uuid.uuid4(), location_id=None, applicant_user_id=uuid.uuid4()
    )
    db.scalar.return_value = True
    settings = get_settings().model_copy(
        update={"onboarding_area_can_review_organizations": False}
    )
    await review_scope(
        db,
        actor("organizations.requests.approve", "organizations.requests.review"),
        settings,
        row,
        "organizations.requests.approve",
    )
    db.scalar.assert_awaited_once()


@pytest.mark.asyncio
async def test_read_all_permission_bypasses_area_lookup():
    db = AsyncMock()
    row = SimpleNamespace(
        id=uuid.uuid4(), location_id=None, applicant_user_id=uuid.uuid4()
    )
    db.scalar.return_value = True
    await review_scope(
        db,
        actor("organizations.requests.read_all"),
        get_settings(),
        row,
        "organizations.requests.read_all",
    )
    db.scalar.assert_awaited_once()


@pytest.mark.asyncio
async def test_area_reviewer_can_review_request_in_assigned_area():
    db = AsyncMock()
    row = SimpleNamespace(
        id=uuid.uuid4(), location_id=uuid.uuid4(), applicant_user_id=uuid.uuid4()
    )
    db.scalar.side_effect = [True, row.id]
    settings = get_settings().model_copy(
        update={"onboarding_area_can_review_organizations": True}
    )
    await review_scope(
        db,
        actor("organizations.requests.approve"),
        settings,
        row,
        "organizations.requests.approve",
    )
    assert db.scalar.await_count == 2
