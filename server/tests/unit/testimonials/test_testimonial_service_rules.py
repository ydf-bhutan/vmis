"""Additional testimonial identity, ownership, and review state rules."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.testimonials.schemas import TestimonialCreate as CreateTestimonial
from app.modules.testimonials.schemas import TestimonialStatus as Status
from app.modules.testimonials.services import testimonials as service


def actor(*permissions, roles=()):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(roles), False)


@pytest.mark.parametrize(
    "profile,expected",
    [
        (None, "sonam"),
        (
            SimpleNamespace(
                first_name=" Sonam ",
                middle_name=None,
                last_name="Dorji",
                full_name=None,
            ),
            "Sonam Dorji",
        ),
        (
            SimpleNamespace(
                first_name=None,
                middle_name=None,
                last_name=None,
                full_name=" Sonam Dorji ",
            ),
            "Sonam Dorji",
        ),
        (
            SimpleNamespace(
                first_name=None, middle_name=None, last_name=None, full_name=" "
            ),
            "sonam",
        ),
    ],
)
def test_display_name_uses_current_profile_then_username(profile, expected):
    assert (
        service.display_name(SimpleNamespace(profile=profile, username="sonam"))
        == expected
    )
    assert service.display_name(None) is None


def test_expired_or_inactive_roles_do_not_define_submitter_type():
    now = datetime.now(UTC)
    user = SimpleNamespace(
        roles=[
            SimpleNamespace(
                role=SimpleNamespace(code="VOLUNTEER", is_active=False), expires_at=None
            ),
            SimpleNamespace(
                role=SimpleNamespace(code="CLUSTER_COORDINATOR", is_active=True),
                expires_at=now - timedelta(days=1),
            ),
            SimpleNamespace(
                role=SimpleNamespace(code="DZONGKHAG_COORDINATOR", is_active=True),
                expires_at=now + timedelta(days=1),
            ),
        ]
    )
    assert service.role_codes(user) == {"DZONGKHAG_COORDINATOR"}
    assert service.user_type(user) == "Dzongkhag Coordinator"
    user.roles = []
    assert service.user_type(user) == "User"


@pytest.mark.asyncio
async def test_missing_testimonial_is_not_found(monkeypatch):
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=None))
    with pytest.raises(HTTPException) as error:
        await service.retrieve(AsyncMock(), uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_retrieve_returns_existing_testimonial(monkeypatch):
    row = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setattr(service.repo, "get", AsyncMock(return_value=row))
    assert await service.retrieve(AsyncMock(), row.id, lock=True) is row


@pytest.mark.asyncio
async def test_own_testimonial_requires_read_permission_before_lookup(monkeypatch):
    lookup = AsyncMock()
    monkeypatch.setattr(service, "retrieve", lookup)
    with pytest.raises(HTTPException) as error:
        await service.retrieve_own(AsyncMock(), actor(), uuid.uuid4())
    assert error.value.status_code == 403
    lookup.assert_not_awaited()


@pytest.mark.asyncio
async def test_allowed_owner_can_read_own_testimonial(monkeypatch):
    owner = actor("testimonials.read_own")
    row = SimpleNamespace(submitter_user_id=owner.user_id)
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    assert await service.retrieve_own(AsyncMock(), owner, uuid.uuid4()) is row


@pytest.mark.asyncio
async def test_submit_creates_pending_testimonial_and_history(monkeypatch):
    submitter = actor("testimonials.create_own", roles={"VOLUNTEER"})
    db = AsyncMock()
    db.add = Mock()
    lookup = AsyncMock(
        side_effect=lambda _db, identifier: SimpleNamespace(id=identifier)
    )
    monkeypatch.setattr(service, "retrieve", lookup)
    data = CreateTestimonial(
        title="Service", experience_description="I helped", lessons_learned="Teamwork"
    )

    await service.create(db, submitter, data)

    rows = [call.args[0] for call in db.add.call_args_list]
    assert len(rows) == 2
    assert rows[0].status == "PENDING"
    assert rows[0].submitter_user_id == submitter.user_id
    assert rows[1].to_status == "PENDING"
    assert rows[1].actor_user_id == submitter.user_id
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_write_rolls_back_and_returns_conflict():
    db = AsyncMock()
    db.commit.side_effect = IntegrityError("INSERT", {}, Exception("duplicate"))
    with pytest.raises(HTTPException) as error:
        async with service.write(db):
            pass
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "initial,target,permission",
    [
        ("PENDING", Status.PUBLISHED, "testimonials.publish"),
        ("PENDING", Status.REJECTED, "testimonials.reject"),
        ("PUBLISHED", Status.UNPUBLISHED, "testimonials.unpublish"),
    ],
)
async def test_status_transition_records_reviewer_and_history(
    monkeypatch, initial, target, permission
):
    reviewer = actor(permission)
    row = SimpleNamespace(
        id=uuid.uuid4(),
        status=initial,
        published_at=None,
        status_changed_by_user_id=None,
        status_changed_at=None,
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    db.add = Mock()

    assert await service.change_status(db, reviewer, row.id, target) is row

    assert row.status == target.value
    assert row.status_changed_by_user_id == reviewer.user_id
    assert (row.published_at is not None) is (target is Status.PUBLISHED)
    history = db.add.call_args.args[0]
    assert history.from_status == initial
    assert history.to_status == target.value
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_repeating_status_is_a_conflict(monkeypatch):
    row = SimpleNamespace(id=uuid.uuid4(), status="PUBLISHED")
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.change_status(
            db, actor("testimonials.publish"), row.id, Status.PUBLISHED
        )
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


def test_testimonial_read_includes_submitter_and_status_history():
    stamp = datetime.now(UTC)
    submitter = SimpleNamespace(
        id=uuid.uuid4(),
        username="sonam",
        email="sonam@example.com",
        profile=None,
        roles=[
            SimpleNamespace(
                role=SimpleNamespace(code="VOLUNTEER", is_active=True),
                expires_at=None,
            )
        ],
    )
    event = SimpleNamespace(
        id=uuid.uuid4(),
        actor_user_id=None,
        actor=None,
        from_status=None,
        to_status="PENDING",
        created_at=stamp,
    )
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=submitter.id,
        submitter=submitter,
        title="Service",
        related_activity=None,
        status="PENDING",
        created_at=stamp,
        updated_at=stamp,
        published_at=None,
        experience_description="I helped",
        lessons_learned="Teamwork",
        status_changed_by_user_id=None,
        status_changed_by=None,
        status_changed_at=None,
        status_events=[event],
    )

    result = service.read(row)

    assert result.submitter_name == "sonam"
    assert result.user_type == "Volunteer"
    assert result.status_events[0].to_status is Status.PENDING
    assert result.status_events[0].actor_name is None
