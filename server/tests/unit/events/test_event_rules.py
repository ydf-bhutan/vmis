"""Event input, publication, and visibility rules without a database."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.events.schemas.event import (
    EventAttendanceUpdateInput,
    EventDraftInput,
    EventReportInput,
)
from app.modules.events.services.events import (
    _validate_publish_ready,
    require_event_visible,
    require_volunteer_event_visible,
)

EVENT_TYPE_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
START = datetime(2026, 11, 1, 9, tzinfo=UTC)


@pytest.mark.parametrize(
    "change",
    [
        {"end_at": START - timedelta(hours=1)},
        {"registration_closes_at": START + timedelta(minutes=1)},
        {"min_age": 20, "max_age": 19},
        {"allowance_amount": "10"},
        {"organization_ids": [EVENT_TYPE_ID]},
        {"skill_ids": [EVENT_TYPE_ID, EVENT_TYPE_ID]},
        {"start_at": START.replace(tzinfo=None)},
        {"capacity": 0},
    ],
)
def test_draft_rejects_inconsistent_schedule_audience_and_limits(change):
    payload = {
        "title": "Cleanup",
        "event_type_id": EVENT_TYPE_ID,
        "start_at": START,
        "timezone_name": "UTC",
    }
    payload.update(change)
    with pytest.raises(ValidationError):
        EventDraftInput(**payload)


def test_restricted_draft_accepts_deduplicated_audience_and_sanitizes_text():
    draft = EventDraftInput(
        title="Cleanup",
        event_type_id=EVENT_TYPE_ID,
        timezone_name="UTC",
        start_at=START,
        end_at=START + timedelta(hours=2),
        registration_closes_at=START,
        visibility_scope="RESTRICTED",
        organization_ids=[EVENT_TYPE_ID],
        description="<p>Help</p><script>alert(1)</script>",
    )
    assert draft.organization_ids == [EVENT_TYPE_ID]
    assert "Help" in draft.description
    assert "<script" not in draft.description


def test_schedule_offsets_must_match_the_declared_event_time_zone():
    with pytest.raises(ValidationError, match="selected event time zone"):
        EventDraftInput(
            title="Cleanup",
            event_type_id=EVENT_TYPE_ID,
            start_at=START,
            timezone_name="Asia/Thimphu",
        )


@pytest.mark.parametrize(
    "change",
    [
        {"start_at": None},
        {"registration_closes_at": None},
        {"allowance_provided": True, "allowance_amount": None},
        {
            "visibility_scope": "RESTRICTED",
            "organization_links": [],
            "dzongkhag_links": [],
        },
        {"venue_name": None, "address": None},
    ],
)
def test_event_cannot_be_submitted_without_publish_requirements(change):
    event = {
        "start_at": START,
        "end_at": START + timedelta(hours=2),
        "capacity": 10,
        "service_hours": 2,
        "registration_closes_at": START,
        "allowance_provided": False,
        "allowance_amount": None,
        "allowance_payment_basis": None,
        "visibility_scope": "ALL_VOLUNTEERS",
        "organization_links": [],
        "dzongkhag_links": [],
        "participation_format": "IN_PERSON",
        "venue_name": "Community hall",
        "address": None,
    }
    event.update(change)
    with pytest.raises(HTTPException) as error:
        _validate_publish_ready(SimpleNamespace(**event))
    assert error.value.status_code == 422


def test_virtual_event_can_be_submitted_without_a_venue():
    event = SimpleNamespace(
        start_at=START,
        end_at=START + timedelta(hours=2),
        capacity=10,
        service_hours=2,
        registration_closes_at=START,
        allowance_provided=False,
        visibility_scope="ALL_VOLUNTEERS",
        participation_format="VIRTUAL",
        venue_name=None,
        address=None,
    )
    _validate_publish_ready(event)


@pytest.mark.parametrize("status", ["DRAFT", "PENDING_APPROVAL", "CANCELLED"])
def test_volunteer_cannot_view_unpublished_or_cancelled_event(status):
    with pytest.raises(HTTPException) as error:
        require_volunteer_event_visible(
            SimpleNamespace(status=status, published_at=START, cancelled_at=None)
        )
    assert error.value.status_code == 404


def test_reviewer_can_view_pending_event_but_not_unrelated_draft():
    actor_id, owner_id = uuid.uuid4(), uuid.uuid4()
    require_event_visible(
        SimpleNamespace(
            created_by_user_id=owner_id, status="PENDING_APPROVAL", approval_requests=[]
        ),
        actor_id,
        is_admin=False,
        can_review=True,
    )
    with pytest.raises(HTTPException) as error:
        require_event_visible(
            SimpleNamespace(
                created_by_user_id=owner_id, status="DRAFT", approval_requests=[]
            ),
            actor_id,
            is_admin=False,
            can_review=True,
        )
    assert error.value.status_code == 404


def test_report_rejects_invisible_content_and_duplicate_attachments():
    with pytest.raises(ValidationError):
        EventReportInput(event_summary="<p></p>", results_challenges="Done")
    with pytest.raises(ValidationError):
        EventReportInput(
            event_summary="Done",
            results_challenges="No issues",
            attachment_file_ids=[EVENT_TYPE_ID, EVENT_TYPE_ID],
        )


def test_attendance_action_is_allowlisted():
    with pytest.raises(ValidationError):
        EventAttendanceUpdateInput(action="DELETE")
