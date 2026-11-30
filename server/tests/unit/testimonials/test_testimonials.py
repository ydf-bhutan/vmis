"""Testimonial submission and review rules in isolation."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.testimonials.schemas import (
    TestimonialCreate as CreateTestimonial,
)
from app.modules.testimonials.schemas import (
    TestimonialStatus as Status,
)
from app.modules.testimonials.services import testimonials as service


def actor(*, permissions=(), roles=(), enrolled=False):
    return WorkflowActor(
        uuid.uuid4(), frozenset(permissions), frozenset(roles), False, enrolled
    )


@pytest.mark.parametrize(
    "permissions,roles,enrolled",
    [
        ((), ("USER",), True),
        (("testimonials.create_own",), ("USER",), False),
        (("testimonials.create_own",), ("ADMIN",), False),
    ],
)
def test_submission_requires_permission_and_eligible_role(permissions, roles, enrolled):
    with pytest.raises(HTTPException) as error:
        service.ensure_submitter(
            actor(permissions=permissions, roles=roles, enrolled=enrolled)
        )
    assert error.value.status_code == 403


def test_volunteer_can_submit_and_input_is_trimmed():
    service.ensure_submitter(
        actor(permissions={"testimonials.create_own"}, roles={"USER"}, enrolled=True)
    )
    data = CreateTestimonial(
        title="  Community work  ",
        related_activity="  ",
        experience_description="  Helped  ",
        lessons_learned="  Teamwork  ",
    )
    assert data.title == "Community work"
    assert data.related_activity is None
    assert data.lessons_learned == "Teamwork"
    with pytest.raises(ValidationError):
        CreateTestimonial(
            title=" ", experience_description="Helped", lessons_learned="Teamwork"
        )


@pytest.mark.asyncio
async def test_owner_cannot_read_another_users_testimonial(monkeypatch):
    current = actor(permissions={"testimonials.read_own"})
    monkeypatch.setattr(
        service,
        "retrieve",
        AsyncMock(return_value=SimpleNamespace(submitter_user_id=uuid.uuid4())),
    )
    with pytest.raises(HTTPException) as error:
        await service.retrieve_own(AsyncMock(), current, uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_unpublish_requires_a_published_testimonial(monkeypatch):
    current = actor(permissions={"testimonials.unpublish"})
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=uuid.uuid4(),
        status="PENDING",
        deleted_at=None,
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.change_status(db, current, row.id, Status.UNPUBLISHED)
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_status_change_requires_its_specific_permission():
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.change_status(
            db,
            actor(permissions={"testimonials.publish"}),
            uuid.uuid4(),
            Status.REJECTED,
        )
    assert error.value.status_code == 403
    db.commit.assert_not_awaited()
