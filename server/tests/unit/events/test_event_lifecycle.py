"""Event lifecycle transitions with persistence and identity boundaries mocked."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.modules.audit.models import AuditOutbox
from app.modules.audit.schemas import AuditEvent
from app.modules.events.schemas.event import EventCancelInput, EventReviewInput
from app.modules.events.services import events as service


@pytest.mark.asyncio
async def test_protected_history_query_constructs_for_event_list():
    db = AsyncMock()
    db.scalars.return_value = []
    event_id = uuid.uuid4()

    assert await service.protected_event_ids(db, [event_id]) == set()
    query = db.scalars.await_args.args[0]
    sql = str(query.compile(dialect=postgresql.dialect()))
    assert "event_session_files" in sql
    assert "JOIN event_sessions" in sql


@pytest.fixture
def context(monkeypatch):
    monkeypatch.setattr(service, "check_coordinators", AsyncMock())
    event_id, actor_id = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    event = SimpleNamespace(
        id=event_id,
        title="Community activity",
        created_by_user_id=actor_id,
        status="DRAFT",
        approval_status="NOT_SUBMITTED",
        approval_requests=[],
        sessions=[],
        published_at=None,
        start_at=now + timedelta(days=1),
        end_at=now + timedelta(days=1, hours=2),
        registration_closes_at=now + timedelta(hours=1),
        capacity=10,
        service_hours=2,
        allowance_provided=False,
        visibility_scope="ALL_VOLUNTEERS",
        participation_format="VIRTUAL",
        venue_name=None,
        meeting_platform="GOOGLE_MEET",
        meeting_platform_name=None,
        meeting_link="https://meet.google.com/abc-defg-hij",
        address=None,
        attendance_finalized_at=None,
        completed_at=None,
        cancelled_at=None,
    )
    db = AsyncMock()
    db.add = Mock()
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    db.scalars.return_value = []
    db.scalar.return_value = 0
    lookup = AsyncMock(return_value=event)
    owner = AsyncMock()
    monkeypatch.setattr(service, "get_event", lookup)
    monkeypatch.setattr(service, "_require_owner_or_admin", owner)
    monkeypatch.setattr(service, "event_read", lambda row, **_: row)
    monkeypatch.setattr(service, "_notify_recipients", AsyncMock())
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
        AsyncMock(return_value=service.EventSubmissionPolicy(submission_mode=mode)),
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
    context, monkeypatch, decision, status
):
    db, event, event_id, actor_id, _, _ = context
    event.created_by_user_id = submitter = uuid.uuid4()
    monkeypatch.setattr(
        service,
        "get_submission_policy",
        AsyncMock(
            return_value=service.EventSubmissionPolicy(submission_mode="DIRECT_PUBLISH")
        ),
    )
    older = SimpleNamespace(
        request_type="PUBLICATION",
        status="PENDING",
        id=uuid.uuid4(),
        submitted_by_user_id=submitter,
        submitted_at=datetime(2025, 1, 1, tzinfo=UTC),
    )
    latest = SimpleNamespace(
        request_type="PUBLICATION",
        status="PENDING",
        id=uuid.uuid4(),
        submitted_by_user_id=submitter,
        submitted_at=datetime.now(UTC),
    )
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
    assert older.status == "PENDING"
    assert (event.published_at is not None) is (decision == "APPROVE")
    decision_row, audit = (call.args[0] for call in db.add.call_args_list)
    assert isinstance(audit, AuditOutbox)
    audit = AuditEvent.model_validate(audit.payload)
    assert decision_row.approval_request_id == latest.id
    assert audit.action == f"EVENT_{latest.status}"
    assert audit.changes["to"] == status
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
async def test_completed_event_records_can_be_finalized(context):
    db, event, event_id, actor_id, _, _ = context
    event.status = "COMPLETED"
    db.scalar.return_value = False
    await service.archive_event(db, event_id, actor_id)
    assert event.status == "ARCHIVED"
    assert event.archived_at is not None
    audit = db.add.call_args.args[0]
    assert isinstance(audit, AuditOutbox)
    audit = AuditEvent.model_validate(audit.payload)
    assert (audit.action, audit.entity_id, audit.actor_user_id) == (
        "FINALIZED",
        event_id,
        actor_id,
    )
    assert audit.changes == {"from": "COMPLETED", "to": "ARCHIVED", "automatic": False}
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("initial", ["OPEN", "CANCELLED"])
async def test_only_completed_events_can_be_finalized(context, initial):
    db, event, event_id, actor_id, _, _ = context
    event.status = initial
    with pytest.raises(HTTPException, match="Only completed events") as error:
        await service.archive_event(db, event_id, actor_id)
    assert error.value.status_code == 409
    assert event.status == initial
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_unresolved_attendance_blocks_finalizing(context):
    db, event, event_id, actor_id, _, _ = context
    event.status = "COMPLETED"
    db.scalar.return_value = True
    with pytest.raises(HTTPException, match="before finalizing") as error:
        await service.archive_event(db, event_id, actor_id)
    assert error.value.status_code == 409
    assert event.status == "COMPLETED"
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["DRAFT", "OPEN", "CANCELLED", "COMPLETED"])
async def test_manager_can_delete_event_without_history(context, monkeypatch, status):
    db, event, event_id, actor_id, lookup, owner = context
    event.status = status
    monkeypatch.setattr(service, "protected_event_ids", AsyncMock(return_value=set()))
    await service.delete_event(db, event_id, actor_id)
    lookup.assert_awaited_once_with(db, event_id, lock=True)
    owner.assert_awaited_once_with(db, event, actor_id)
    db.delete.assert_awaited_once_with(event)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_draft_only_delete_rechecks_current_state_after_locking(context):
    db, event, event_id, actor_id, lookup, _ = context
    event.status = "OPEN"
    with pytest.raises(HTTPException, match="Only draft or rejected events") as error:
        await service.delete_event(db, event_id, actor_id, drafts_only=True)
    assert error.value.status_code == 409
    lookup.assert_awaited_once_with(db, event_id, lock=True)
    db.delete.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("action", [service.delete_event, service.unpublish_event])
async def test_event_history_blocks_destructive_transitions(
    context, monkeypatch, action
):
    db, event, event_id, actor_id, lookup, _ = context
    event.status = "OPEN"
    event.published_at = datetime.now(UTC)
    monkeypatch.setattr(
        service, "protected_event_ids", AsyncMock(return_value={event_id})
    )
    with pytest.raises(HTTPException, match="registration history") as error:
        await action(db, event_id, actor_id)
    assert error.value.status_code == 409
    assert event.status == "OPEN"
    lookup.assert_awaited_once_with(db, event_id, lock=True)
    db.delete.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_unpublish_returns_event_to_draft_and_retains_review_history(
    context, monkeypatch
):
    db, event, event_id, actor_id, _, _ = context
    event.status = "OPEN"
    event.approval_status = "APPROVED"
    event.published_at = datetime.now(UTC)
    approval = SimpleNamespace(status="APPROVED")
    event.approval_requests = [approval]
    monkeypatch.setattr(service, "protected_event_ids", AsyncMock(return_value=set()))
    assert await service.unpublish_event(db, event_id, actor_id) is event
    assert event.status == "DRAFT"
    assert event.approval_status == "NOT_SUBMITTED"
    assert event.published_at is None
    assert event.approval_requests == [approval]
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_publish_rejects_elapsed_registration_deadline(context, monkeypatch):
    db, event, event_id, actor_id, _, _ = context
    event.registration_closes_at = datetime.now(UTC) - timedelta(minutes=1)
    monkeypatch.setattr(
        service,
        "get_submission_policy",
        AsyncMock(
            return_value=service.EventSubmissionPolicy(submission_mode="DIRECT_PUBLISH")
        ),
    )
    with pytest.raises(HTTPException, match="future registration deadline"):
        await service.publish_event(db, event_id, actor_id)
    assert event.status == "DRAFT"
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_live_edit_and_change_review_preserve_reserved_capacity(
    context, monkeypatch
):
    db, event, _, _, _, _ = context
    db.scalar.return_value = 10
    now = datetime.now(UTC)
    current = {key: None for key in service.EVENT_CHANGE_FIELD_LABELS}
    current.update(
        start_at=event.start_at,
        sessions=[],
        audience_user_ids=[],
        organization_ids=[],
        dzongkhag_ids=[],
    )
    monkeypatch.setattr(service, "_event_change_current_values", lambda _: current)
    proposed = SimpleNamespace(**{**current, "capacity": 9})
    with pytest.raises(HTTPException, match="cover all 10"):
        await service._validate_published_edit(
            db, event, proposed, now, event.created_by_user_id
        )
    proposed.capacity = 10
    await service._validate_published_edit(
        db, event, proposed, now, event.created_by_user_id
    )
    proposed.capacity = None
    await service._validate_published_edit(
        db, event, proposed, now, event.created_by_user_id
    )
    proposed.start_at = event.start_at + timedelta(hours=1)
    with pytest.raises(HTTPException, match="Start date and time"):
        await service._validate_published_edit(
            db, event, proposed, now, event.created_by_user_id
        )


def test_unlimited_event_is_ready_for_publication(context):
    _, event, _, _, _, _ = context
    event.capacity = None
    service._validate_publish_ready(event)


def test_publishing_needs_the_start_at_least_thirty_minutes_ahead():
    from datetime import UTC, datetime, timedelta
    from types import SimpleNamespace

    from fastapi import HTTPException

    from app.modules.events.services.events import (
        MINIMUM_START_LEAD,
        _validate_publication_window,
    )

    now = datetime(2026, 12, 17, 9, 0, tzinfo=UTC)

    def event(starts_in):
        return SimpleNamespace(
            start_at=now + starts_in,
            registration_closes_at=now + starts_in - timedelta(minutes=5),
        )

    # Later the same day is fine, with enough time for volunteers to register.
    _validate_publication_window(
        event(timedelta(minutes=30)), now, lead=MINIMUM_START_LEAD
    )
    with pytest.raises(HTTPException) as error:
        _validate_publication_window(
            event(timedelta(minutes=20)), now, lead=MINIMUM_START_LEAD
        )
    assert error.value.status_code == 409
    assert "at least 30 minutes" in error.value.detail
    # Approval keeps the plain rule: a start that is still in the future.
    _validate_publication_window(event(timedelta(minutes=20)), now)
