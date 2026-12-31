"""Additional testimonial identity, ownership, and review state rules."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.testimonials.schemas import StaffTestimonialCreate as StaffCreate
from app.modules.testimonials.schemas import TestimonialCreate as CreateTestimonial
from app.modules.testimonials.schemas import TestimonialStatus as Status
from app.modules.testimonials.services import testimonials as service


def database():
    """A session double whose audit snapshot lookups find no rows."""
    db = AsyncMock()
    db.add = Mock()
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    return db


def actor(*permissions, roles=()):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(roles), False)


@pytest.mark.parametrize(
    "profile,expected",
    [
        (None, "sonam"),
        (
            SimpleNamespace(
                first_name=" Sonam ",
                last_name="Dorji",
                full_name=None,
            ),
            "Sonam Dorji",
        ),
        (
            SimpleNamespace(
                first_name=None,
                last_name=None,
                full_name=" Sonam Dorji ",
            ),
            "Sonam Dorji",
        ),
        (
            SimpleNamespace(first_name=None, last_name=None, full_name=" "),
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
        volunteer_enrolled_at=None,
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
        ],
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
    row = SimpleNamespace(submitter_user_id=owner.user_id, deleted_at=None)
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    assert await service.retrieve_own(AsyncMock(), owner, uuid.uuid4()) is row


@pytest.mark.asyncio
async def test_submit_creates_pending_testimonial_and_history(monkeypatch):
    submitter = actor("testimonials.create_own", roles={"VOLUNTEER"})
    db = database()

    async def assign_id():
        row = db.add.call_args_list[0].args[0]
        row.id = row.id or uuid.uuid4()

    db.flush.side_effect = assign_id
    lookup = AsyncMock(
        side_effect=lambda _db, identifier: SimpleNamespace(id=identifier)
    )
    monkeypatch.setattr(service, "retrieve", lookup)
    data = CreateTestimonial(
        title="Service", experience_description="I helped", lessons_learned="Teamwork"
    )

    await service.create(db, submitter, data)

    rows = [call.args[0] for call in db.add.call_args_list]
    assert len(rows) == 4
    assert rows[0].status == "PENDING"
    assert rows[0].submitter_user_id == submitter.user_id
    assert rows[1].to_status == "PENDING"
    assert rows[1].actor_user_id == submitter.user_id
    assert rows[2].payload["action"] == "testimonial_submitted"
    assert rows[3].topic == "testimonial.REVIEW_REQUIRED"
    assert rows[3].payload == {"entity_id": str(rows[0].id)}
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
        submitter_user_id=uuid.uuid4(),
        status=initial,
        deleted_at=None,
        published_at=None,
        status_changed_by_user_id=None,
        status_changed_at=None,
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = database()

    tell = AsyncMock()
    monkeypatch.setattr(service, "tell_author", tell)
    assert await service.change_status(db, reviewer, row.id, target) is row
    tell.assert_awaited_once()

    assert row.status == target.value
    assert row.status_changed_by_user_id == reviewer.user_id
    assert (row.published_at is not None) is (target is Status.PUBLISHED)
    history, audit = (call.args[0] for call in db.add.call_args_list)
    assert history.from_status == initial
    assert history.to_status == target.value
    assert audit.payload["action"] == f"testimonial_{target.value.lower()}"
    assert audit.payload["changes"] == {"from": initial, "to": target.value}
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_repeating_status_is_a_conflict(monkeypatch):
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=uuid.uuid4(),
        status="PUBLISHED",
        deleted_at=None,
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await service.change_status(
            db, actor("testimonials.publish"), row.id, Status.PUBLISHED
        )
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_published_testimonial_requires_unpublish_before_rejection(monkeypatch):
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=uuid.uuid4(),
        status="PUBLISHED",
        deleted_at=None,
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    db.add = Mock()
    with pytest.raises(HTTPException) as error:
        await service.change_status(
            db, actor("testimonials.reject"), row.id, Status.REJECTED
        )
    assert error.value.status_code == 409
    assert row.status == "PUBLISHED"
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()


def test_public_projection_excludes_private_submission_and_review_fields():
    row = SimpleNamespace(
        id=uuid.uuid4(),
        experience_description="My experience",
        submitter=SimpleNamespace(
            username="sonam", profile=None, roles=[], volunteer_enrolled_at=None
        ),
        submitter_email="private@example.test",
        lessons_learned="Private review content",
        status_events=["Private history"],
    )
    result = service.public_read(row).model_dump(mode="json")
    assert result == {
        "id": str(row.id),
        "quote": "My experience",
        "name": "sonam",
        "role": "User",
    }


def test_added_story_shows_the_entered_author_publicly_and_in_review():
    stamp = datetime.now(UTC)
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=None,
        submitter=None,
        author_name="Karma Wangmo",
        author_role="Community partner, Paro",
        created_by=SimpleNamespace(username="staff", profile=None),
        consent_confirmed_at=stamp,
        title="Clean-up day",
        status="PUBLISHED",
        deleted_at=None,
        created_at=stamp,
        updated_at=stamp,
        published_at=stamp,
        experience_description="The river looked new again.",
        lessons_learned=None,
        status_changed_by_user_id=None,
        status_changed_by=None,
        status_changed_at=stamp,
        status_events=[],
    )

    assert service.public_read(row).model_dump(exclude={"id"}) == {
        "quote": "The river looked new again.",
        "name": "Karma Wangmo",
        "role": "Community partner, Paro",
    }
    result = service.read(row)
    assert result.source == "ADDED"
    assert result.submitter_email is None
    assert result.added_by_name == "staff"
    assert result.lessons_learned is None


def staff_story(**changes):
    values = {
        "author_name": " Karma Wangmo ",
        "author_role": "Community partner",
        "title": "Clean-up day",
        "quote": "The river looked new again.",
        "consent_confirmed": True,
    }
    return {**values, **changes}


def test_added_story_requires_consent_and_trims_author():
    data = StaffCreate(**staff_story())
    assert data.author_name == "Karma Wangmo"
    assert data.publish is False
    for invalid in (
        staff_story(consent_confirmed=False),
        staff_story(author_name=" "),
        staff_story(author_role="x" * 121),
        staff_story(lessons_learned="Not part of an added story"),
    ):
        with pytest.raises(ValidationError):
            StaffCreate(**invalid)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "grants,publish",
    [
        (("testimonials.publish",), False),
        (("testimonials.create",), True),
    ],
)
async def test_adding_a_story_needs_create_and_publish_to_publish(grants, publish):
    db = Mock()
    with pytest.raises(HTTPException) as error:
        await service.create_on_behalf(
            db, actor(*grants), StaffCreate(**staff_story(publish=publish))
        )
    assert error.value.status_code == 403
    db.add.assert_not_called()


def test_testimonial_read_includes_submitter_and_status_history():
    stamp = datetime.now(UTC)
    submitter = SimpleNamespace(
        id=uuid.uuid4(),
        username="sonam",
        email="sonam@example.com",
        profile=None,
        roles=[],
        volunteer_enrolled_at=stamp,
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
        status="PENDING",
        deleted_at=None,
        created_at=stamp,
        updated_at=stamp,
        published_at=None,
        experience_description="I helped",
        lessons_learned="Teamwork",
        created_by=None,
        consent_confirmed_at=None,
        status_changed_by_user_id=None,
        status_changed_by=None,
        status_changed_at=None,
        status_events=[event],
    )

    result = service.read(row)

    assert result.source == "SUBMITTED"
    assert result.submitter_name == "sonam"
    assert result.user_type == "Volunteer"
    assert result.status_events[0].to_status is Status.PENDING
    assert result.status_events[0].actor_name is None


@pytest.mark.asyncio
@pytest.mark.parametrize("initial", ["PENDING", "PUBLISHED", "REJECTED", "UNPUBLISHED"])
async def test_owner_withdrawal_locks_and_retains_publication_and_history(
    monkeypatch, initial
):
    owner = actor("testimonials.withdraw_own")
    published_at = datetime.now(UTC) if initial == "PUBLISHED" else None
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=owner.user_id,
        status=initial,
        deleted_at=None,
        published_at=published_at,
    )
    lookup = AsyncMock(return_value=row)
    monkeypatch.setattr(service, "retrieve", lookup)
    db = database()

    assert await service.withdraw(db, owner, row.id) is row

    assert lookup.await_args_list[0].kwargs == {"lock": True}
    assert row.status == "WITHDRAWN"
    assert row.published_at == published_at
    assert row.status_changed_by_user_id == owner.user_id
    assert row.status_changed_at is not None
    history, audit = (call.args[0] for call in db.add.call_args_list)
    assert history.from_status == initial
    assert history.to_status == "WITHDRAWN"
    assert audit.payload["action"] == "testimonial_withdrawn"
    assert history.actor_user_id == owner.user_id
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_withdrawal_requires_permission_before_lookup(monkeypatch):
    lookup = AsyncMock()
    monkeypatch.setattr(service, "retrieve", lookup)
    with pytest.raises(HTTPException) as error:
        await service.withdraw(
            AsyncMock(), actor("testimonials.read_own"), uuid.uuid4()
        )
    assert error.value.status_code == 403
    lookup.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "own,status,expected", [(False, "PENDING", 404), (True, "WITHDRAWN", 409)]
)
async def test_invalid_withdrawal_does_not_write_history(
    monkeypatch, own, status, expected
):
    owner = actor("testimonials.withdraw_own")
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=owner.user_id if own else uuid.uuid4(),
        status=status,
        deleted_at=None,
    )
    monkeypatch.setattr(service, "retrieve", AsyncMock(return_value=row))
    db = AsyncMock()
    db.add = Mock()
    with pytest.raises(HTTPException) as error:
        await service.withdraw(db, owner, row.id)
    assert error.value.status_code == expected
    assert row.status == status
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "target,permission",
    [
        (Status.PUBLISHED, "testimonials.publish"),
        (Status.REJECTED, "testimonials.reject"),
        (Status.UNPUBLISHED, "testimonials.unpublish"),
    ],
)
async def test_withdrawn_testimonial_cannot_be_moderated(
    monkeypatch, target, permission
):
    row = SimpleNamespace(
        id=uuid.uuid4(),
        submitter_user_id=uuid.uuid4(),
        status="WITHDRAWN",
        deleted_at=None,
    )
    lookup = AsyncMock(return_value=row)
    monkeypatch.setattr(service, "retrieve", lookup)
    db = AsyncMock()
    db.add = Mock()
    with pytest.raises(HTTPException) as error:
        await service.change_status(db, actor(permission), row.id, target)
    assert error.value.status_code == 409
    assert row.status == "WITHDRAWN"
    assert lookup.await_args.kwargs == {"lock": True}
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()
