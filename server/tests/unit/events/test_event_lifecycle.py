"""Event lifecycle transitions with persistence and identity boundaries mocked."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.events.schemas.event import EventCancelInput, EventReviewInput
from app.modules.events.services import events as service


@pytest.fixture
def context(monkeypatch):
    event_id, actor_id = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    event = SimpleNamespace(
        id=event_id,
        created_by_user_id=actor_id,
        status="DRAFT",
        approval_status="NOT_SUBMITTED",
        approval_requests=[],
        published_at=None,
        start_at=now + timedelta(days=1),
        end_at=now + timedelta(days=1, hours=2),
        registration_closes_at=now + timedelta(hours=1),
        capacity=10,
        allowance_provided=False,
        visibility_scope="ALL_VOLUNTEERS",
        participation_format="VIRTUAL",
        venue_name=None,
        address=None,
    )
    db = AsyncMock()
    db.add = Mock()
    lookup = AsyncMock(return_value=event)
    owner = AsyncMock()
    monkeypatch.setattr(service, "get_event", lookup)
    monkeypatch.setattr(service, "_require_owner_or_admin", owner)
    monkeypatch.setattr(service, "event_read", lambda row, **_: row)
    return db, event, event_id, actor_id, lookup, owner


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode,status",
    [("APPROVAL_REQUIRED", "PENDING_APPROVAL"), ("DIRECT_PUBLISH", "OPEN")],
)
async def test_submit_draft_respects_publication_policy(
    context, monkeypatch, mode, status
):
    db, event, event_id, actor_id, _, owner = context
    monkeypatch.setattr(
        service,
        "get_submission_policy",
        AsyncMock(return_value=SimpleNamespace(submission_mode=mode)),
    )

    assert await service.publish_event(db, event_id, actor_id) is event

    assert event.status == status
    assert (event.published_at is not None) is (mode == "DIRECT_PUBLISH")
    assert len(event.approval_requests) == (1 if mode == "APPROVAL_REQUIRED" else 0)
    owner.assert_awaited_once_with(db, event, actor_id)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_rejected_event_is_hidden_from_nonowner_before_permission_check(context):
    db, event, event_id, _, _, owner = context
    event.status = "REJECTED"
    with pytest.raises(HTTPException) as error:
        await service.publish_event(db, event_id, uuid.uuid4())
    assert error.value.status_code == 404
    owner.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "decision,status",
    [("APPROVE", "OPEN"), ("REJECT", "REJECTED")],
)
async def test_review_records_decision_and_resolves_latest_request(
    context, decision, status
):
    db, event, event_id, actor_id, _, _ = context
    older = SimpleNamespace(
        id=uuid.uuid4(), submitted_at=datetime(2025, 1, 1, tzinfo=UTC)
    )
    latest = SimpleNamespace(id=uuid.uuid4(), submitted_at=datetime.now(UTC))
    event.status = "PENDING_APPROVAL"
    event.approval_requests = [older, latest]

    assert (
        await service.review_event(
            db,
            event_id,
            EventReviewInput(decision=decision, comment="Reviewed"),
            actor_id,
        )
        is event
    )

    assert event.status == status
    assert latest.status == ("APPROVED" if decision == "APPROVE" else "REJECTED")
    assert latest.reviewed_by_user_id == actor_id
    assert not hasattr(older, "status")
    assert (event.published_at is not None) is (decision == "APPROVE")
    db.add.assert_called_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_nonpending_event_cannot_be_reviewed(context):
    db, _, event_id, actor_id, _, _ = context
    with pytest.raises(HTTPException) as error:
        await service.review_event(
            db, event_id, EventReviewInput(decision="APPROVE"), actor_id
        )
    assert error.value.status_code == 409
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("initial", ["OPEN", "PENDING_APPROVAL"])
async def test_owner_can_cancel_published_or_pending_event(context, initial):
    db, event, event_id, actor_id, _, _ = context
    event.status = initial
    await service.cancel_event(
        db, event_id, EventCancelInput(reason="Weather"), actor_id
    )
    assert event.status == "CANCELLED"
    assert event.cancellation_reason == "Weather"
    assert event.cancelled_at is not None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_draft_cannot_be_cancelled(context):
    db, _, event_id, actor_id, _, _ = context
    with pytest.raises(HTTPException) as error:
        await service.cancel_event(
            db, event_id, EventCancelInput(reason="Weather"), actor_id
        )
    assert error.value.status_code == 409
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_published_event_can_be_completed(context, monkeypatch):
    db, event, event_id, actor_id, _, _ = context
    event.status = "OPEN"
    event.published_at = datetime.now(UTC)
    monkeypatch.setattr(
        service, "participant_counts", AsyncMock(return_value={event_id: (4, 3)})
    )
    await service.complete_event(db, event_id, actor_id)
    assert event.status == "COMPLETED"
    assert event.completed_at is not None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_unpublished_event_cannot_be_completed(context):
    db, _, event_id, actor_id, _, _ = context
    with pytest.raises(HTTPException) as error:
        await service.complete_event(db, event_id, actor_id)
    assert error.value.status_code == 409
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("initial", ["COMPLETED", "CANCELLED"])
async def test_finished_event_can_be_archived(context, initial):
    db, event, event_id, actor_id, _, _ = context
    event.status = initial
    await service.archive_event(db, event_id, actor_id)
    assert event.status == "ARCHIVED"
    assert event.archived_at is not None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_open_event_cannot_be_archived(context):
    db, event, event_id, actor_id, _, _ = context
    event.status = "OPEN"
    with pytest.raises(HTTPException) as error:
        await service.archive_event(db, event_id, actor_id)
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_only_drafts_can_be_deleted(context):
    db, event, event_id, actor_id, _, _ = context
    await service.delete_draft(db, event_id, actor_id)
    db.delete.assert_awaited_once_with(event)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_published_event_cannot_be_deleted(context):
    db, event, event_id, actor_id, _, _ = context
    event.status = "OPEN"
    with pytest.raises(HTTPException) as error:
        await service.delete_draft(db, event_id, actor_id)
    assert error.value.status_code == 409
    db.delete.assert_not_awaited()
