"""Event input, publication, and visibility rules without a database."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.events.models import Event
from app.modules.events.schemas.attendance import EventAttendanceUpdateInput
from app.modules.events.schemas.draft import EventDraftInput
from app.modules.events.schemas.report import EventReportInput
from app.modules.events.services.event_access import require_event_visible
from app.modules.events.services.event_draft_fields import apply_input as _apply_input
from app.modules.events.services.event_publishing import (
    validate_publish_ready as _validate_publish_ready,
)
from app.modules.events.services.opportunities import (
    _registered_meeting_link,
    require_volunteer_event_visible,
)

EVENT_TYPE_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
START = datetime(2026, 11, 1, 9, tzinfo=UTC)


@pytest.mark.parametrize(
    "change",
    [
        {"end_at": START - timedelta(hours=1)},
        {
            "end_at": START + timedelta(hours=1),
            "registration_closes_at": START + timedelta(days=1),
        },
        {
            # Registration must close by the start, not part-way through.
            "end_at": START + timedelta(hours=2),
            "registration_closes_at": START + timedelta(minutes=30),
        },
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
            "audience_user_links": [],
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
        meeting_platform="GOOGLE_MEET",
        meeting_platform_name=None,
        meeting_link="https://meet.google.com/abc-defg-hij",
    )
    _validate_publish_ready(event)


@pytest.mark.parametrize("participation_format", ["VIRTUAL", "HYBRID"])
def test_online_event_needs_meeting_details_before_submission(
    participation_format,
):
    event = SimpleNamespace(
        start_at=START,
        end_at=START + timedelta(hours=2),
        capacity=10,
        service_hours=2,
        registration_closes_at=START,
        allowance_provided=False,
        visibility_scope="ALL_VOLUNTEERS",
        participation_format=participation_format,
        venue_name="Community hall" if participation_format == "HYBRID" else None,
        address=None,
        meeting_platform="ZOOM",
        meeting_platform_name=None,
        meeting_link=None,
    )
    with pytest.raises(HTTPException, match="meeting platform and link"):
        _validate_publish_ready(event)


@pytest.mark.parametrize(
    "link",
    [
        "javascript:alert(1)",
        "http://meet.google.com/abc",
        "https://user:pass@example.com/room",
    ],
)
def test_meeting_link_requires_https_without_credentials(link):
    with pytest.raises(ValidationError, match="valid HTTPS meeting link"):
        EventDraftInput(
            title="Online cleanup",
            event_type_id=EVENT_TYPE_ID,
            participation_format="VIRTUAL",
            meeting_platform="OTHER",
            meeting_platform_name="Example service",
            meeting_link=link,
        )


def test_in_person_draft_clears_online_meeting_details():
    draft = EventDraftInput(
        title="Cleanup",
        event_type_id=EVENT_TYPE_ID,
        participation_format="IN_PERSON",
        meeting_platform="ZOOM",
        meeting_link="https://zoom.us/j/123456789",
    )
    assert draft.meeting_platform is None
    assert draft.meeting_link is None


@pytest.mark.parametrize("status", [None, "CANCELLED", "REGISTERED"])
def test_meeting_link_is_only_available_to_active_registrations(status):
    event = SimpleNamespace(meeting_link="https://meet.google.com/abc-defg-hij")
    registration = SimpleNamespace(status=status) if status else None
    assert _registered_meeting_link(event, registration) == (
        event.meeting_link if status == "REGISTERED" else None
    )


@pytest.mark.parametrize("status", ["DRAFT", "PENDING_APPROVAL", "CANCELLED"])
def test_volunteer_cannot_view_unpublished_or_cancelled_event(status):
    with pytest.raises(HTTPException) as error:
        require_volunteer_event_visible(
            SimpleNamespace(status=status, published_at=START, cancelled_at=None)
        )
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_reviewer_can_view_pending_event_but_not_unrelated_draft():
    actor_id, owner_id = uuid.uuid4(), uuid.uuid4()
    db = AsyncMock()
    db.scalars.return_value = []
    await require_event_visible(
        db,
        SimpleNamespace(
            created_by_user_id=owner_id, status="PENDING_APPROVAL", approval_requests=[]
        ),
        actor_id,
        is_admin=False,
        can_review=True,
    )
    with pytest.raises(HTTPException) as error:
        await require_event_visible(
            db,
            SimpleNamespace(
                id=uuid.uuid4(),
                created_by_user_id=owner_id,
                status="DRAFT",
                approval_requests=[],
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


@pytest.mark.asyncio
async def test_a_new_or_changed_deadline_must_be_later_than_now():
    now = datetime.now(UTC)
    past = now - timedelta(minutes=5)
    draft = EventDraftInput(
        title="Cleanup",
        event_type_id=EVENT_TYPE_ID,
        timezone_name="UTC",
        start_at=now + timedelta(days=2),
        end_at=now + timedelta(days=2, hours=2),
        registration_closes_at=past,
    )
    db = AsyncMock()
    db.scalar.return_value = None  # stop at the next check
    with pytest.raises(HTTPException) as caught:
        await _apply_input(db, Event(), draft, uuid.uuid4())
    assert caught.value.status_code == 422
    assert "later than now" in caught.value.detail

    # An unchanged past deadline does not block editing other details.
    with pytest.raises(HTTPException) as caught:
        await _apply_input(db, Event(registration_closes_at=past), draft, uuid.uuid4())
    assert "event type" in caught.value.detail
