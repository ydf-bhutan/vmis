"""Announcement publication and scheduling rules without external services."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.announcements.schemas.announcement import (
    AnnouncementCreate,
    AnnouncementUpdate,
)
from app.modules.announcements.services import (
    announcement_audience as announcement_audience_service,
)
from app.modules.announcements.services import (
    announcement_rules as announcement_rules_service,
)
from app.modules.announcements.services import announcements as announcements_service
from app.modules.announcements.services import publishing as publishing_service
from app.modules.onboarding.services.common import WorkflowActor


def actor(*permissions):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), False)


@pytest.fixture
def context(monkeypatch):
    db = AsyncMock()
    db.add = Mock()
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    db.scalars.return_value = []
    row = SimpleNamespace(
        id=uuid.uuid4(),
        title="Community update",
        content="Details",
        status="DRAFT",
        target_all=True,
        roles=[],
        locations=[],
        organizations=[],
        scheduled_at=None,
        published_at=None,
        archived_at=None,
        publish_method=None,
        edited_at=None,
        deleted_at=None,
        is_pinned=False,
        pinned_until=None,
        attachments=[],
        updated_at=datetime(2026, 11, 1, tzinfo=UTC),
    )
    for module in (
        announcement_rules_service,
        announcements_service,
        publishing_service,
    ):
        monkeypatch.setattr(module, "retrieve", AsyncMock(return_value=row))
    files = SimpleNamespace(db=db)
    reviewer = actor(
        "announcements.create",
        "announcements.update",
        "announcements.publish",
        "announcements.archive",
        "announcements.delete",
    )
    return db, row, files, reviewer


@pytest.mark.parametrize("title,content", [(" ", " "), ("", "<p></p>")])
def test_empty_draft_is_rejected(title, content):
    with pytest.raises(HTTPException) as error:
        announcement_rules_service.validate_draft(title, content)
    assert error.value.status_code == 422


@pytest.mark.parametrize("title", ["x", "a" * 201])
def test_publication_requires_bounded_title(title):
    with pytest.raises(HTTPException) as error:
        announcement_rules_service.validate_publish_title(title)
    assert error.value.status_code == 422


def test_targeted_publication_requires_audience_and_future_schedule():
    row = SimpleNamespace(
        title="Community update",
        content="<p>Meet at the hall.</p>",
        target_all=False,
        roles=[],
        locations=[],
        organizations=[],
    )
    with pytest.raises(HTTPException) as error:
        announcement_rules_service.validate_publish(row)
    assert error.value.status_code == 422
    row.roles = [object()]
    with pytest.raises(HTTPException) as error:
        announcement_rules_service.validate_publish(
            row, schedule=datetime.now(UTC) - timedelta(days=1)
        )
    assert error.value.status_code == 422
    announcement_rules_service.validate_publish(
        row, schedule=datetime.now(UTC) + timedelta(days=1)
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("initial", ["DRAFT", "SCHEDULED"])
async def test_publish_makes_eligible_announcement_visible(context, initial):
    db, row, files, reviewer = context
    row.status = initial
    await publishing_service.publish(files, reviewer, row.id)
    assert row.status == "PUBLISHED"
    assert row.publish_method == "NOW"
    assert row.published_at is not None
    assert row.scheduled_at is None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_published_announcement_cannot_be_published_again(context):
    db, row, files, reviewer = context
    row.status = "PUBLISHED"
    with pytest.raises(HTTPException) as error:
        await publishing_service.publish(files, reviewer, row.id)
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_schedule_and_cancel_return_to_draft(context):
    db, row, files, reviewer = context
    when = datetime.now(UTC) + timedelta(days=1)
    await publishing_service.schedule(files, reviewer, row.id, when)
    assert row.status == "SCHEDULED"
    assert row.scheduled_at == when
    await publishing_service.cancel_schedule(files, reviewer, row.id)
    assert row.status == "DRAFT"
    assert row.scheduled_at is None
    assert db.commit.await_count == 2


@pytest.mark.asyncio
async def test_only_scheduled_announcement_can_be_cancelled(context):
    db, row, files, reviewer = context
    with pytest.raises(HTTPException) as error:
        await publishing_service.cancel_schedule(files, reviewer, row.id)
    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_archive_requires_published_state(context):
    db, row, files, reviewer = context
    with pytest.raises(HTTPException) as error:
        await publishing_service.archive(files, reviewer, row.id)
    assert error.value.status_code == 409
    row.status = "PUBLISHED"
    await publishing_service.archive(files, reviewer, row.id)
    assert row.status == "ARCHIVED"
    assert row.archived_at is not None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_archived_announcement_cannot_be_updated(context, monkeypatch):
    db, row, files, reviewer = context
    row.status = "ARCHIVED"
    with pytest.raises(HTTPException) as error:
        await announcements_service.update(
            files,
            reviewer,
            row.id,
            AnnouncementUpdate(title="Updated", content="Details"),
        )
    assert error.value.status_code == 409
    row.status = "DRAFT"
    for module in (announcement_audience_service, announcements_service):
        monkeypatch.setattr(module, "replace_audience", AsyncMock())
    await announcements_service.update(
        files,
        reviewer,
        row.id,
        AnnouncementUpdate(title="Updated", content="Details"),
    )
    assert row.title == "Updated"
    assert row.updated_by_user_id == reviewer.user_id
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["DRAFT", "SCHEDULED", "PUBLISHED"])
async def test_edit_metadata_marks_only_changes_after_publication(
    context, monkeypatch, state
):
    db, row, files, reviewer = context
    row.status = state
    row.published_at = (
        datetime(2026, 11, 1, tzinfo=UTC) if state == "PUBLISHED" else None
    )
    for module in (announcement_audience_service, announcements_service):
        monkeypatch.setattr(module, "replace_audience", AsyncMock())
    await announcements_service.update(
        files,
        reviewer,
        row.id,
        AnnouncementUpdate(title="Updated title", content="Details"),
    )
    assert (row.edited_at is not None) == (state == "PUBLISHED")
    assert row.status == state
    assert db.add.call_args.args[0].payload["changes"] == {"fields": ["title"]}
    edited = row.edited_at
    db.add.reset_mock()
    await announcements_service.update(
        files,
        reviewer,
        row.id,
        AnnouncementUpdate(title="Updated title", content="Details"),
    )
    assert row.edited_at == edited
    db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["SCHEDULED", "PUBLISHED"])
async def test_draft_editor_cannot_change_scheduled_or_published_content(
    context, state
):
    db, row, files, _ = context
    row.status = state
    with pytest.raises(HTTPException) as error:
        await announcements_service.update(
            files,
            actor("announcements.update"),
            row.id,
            AnnouncementUpdate(title="Updated", content="Details"),
        )
    assert error.value.status_code == 403
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_stale_edit_does_not_overwrite_content(context):
    db, row, files, reviewer = context
    with pytest.raises(HTTPException) as error:
        await announcements_service.update(
            files,
            reviewer,
            row.id,
            AnnouncementUpdate(
                title="Updated",
                content="Details",
                expected_updated_at=row.updated_at - timedelta(seconds=1),
            ),
        )
    assert error.value.status_code == 409
    assert row.title == "Community update"
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_retains_record_and_audits_actor(context):
    db, row, files, reviewer = context
    await announcements_service.remove(files, reviewer, row.id)
    assert row.deleted_at and row.deleted_by_user_id == reviewer.user_id
    assert db.add.call_args.args[0].payload["action"] == "announcement_deleted"
    db.delete.assert_not_awaited()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action,expected",
    [("DRAFT", "DRAFT"), ("PUBLISH_NOW", "PUBLISHED"), ("SCHEDULE", "SCHEDULED")],
)
async def test_creation_action_sets_expected_state(
    context, monkeypatch, action, expected
):
    db, _, files, reviewer = context
    db.add = Mock()

    async def apply_database_defaults():
        created = db.add.call_args.args[0]
        if created.id is None:
            created.id = uuid.uuid4()
            created.status = "DRAFT"
            created.target_all = True

    db.flush.side_effect = apply_database_defaults
    for module in (announcement_audience_service, announcements_service):
        monkeypatch.setattr(module, "replace_audience", AsyncMock())
    when = datetime.now(UTC) + timedelta(days=1)
    data = AnnouncementCreate(
        title="Community update",
        content="Details",
        action=action,
        scheduled_at=when if action == "SCHEDULE" else None,
    )
    await announcements_service.create(files, reviewer, data)
    created, audit = (call.args[0] for call in db.add.call_args_list)
    assert created.status == expected
    assert audit.payload["action"] == "announcement_created"
    assert audit.payload["changes"]["status"] == expected
    assert ("scheduled_at" in audit.payload["changes"]) == (action == "SCHEDULE")
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_due_publisher_handles_empty_and_due_rows():
    db = AsyncMock()
    db.add = Mock()
    db.execute.return_value = Mock(
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None)))
    )
    due = datetime(2026, 11, 1, tzinfo=UTC)
    first, second = (
        SimpleNamespace(id=uuid.uuid4(), status="SCHEDULED", scheduled_at=due)
        for _ in range(2)
    )
    db.scalars.return_value.all = Mock(return_value=[first, second])
    assert await publishing_service.publish_due(db, limit=2) == 2
    assert first.status == second.status == "PUBLISHED"
    assert first.published_at == second.published_at
    events = [call.args[0].payload for call in db.add.call_args_list]
    assert [event["entity_id"] for event in events] == [str(first.id), str(second.id)]
    assert all(
        event["actor_type"] == "system"
        and event["actor_snapshot"] == {"name": "Announcement publisher"}
        for event in events
    )
    db.commit.assert_awaited_once()
