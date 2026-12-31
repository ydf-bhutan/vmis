"""Registration and attendance rules with database boundaries mocked."""

import base64
import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.events.repositories import access as access_repo
from app.modules.events.schemas.attendance import EventAttendanceScanInput
from app.modules.events.services import attendance as attendance_service
from app.modules.events.services import (
    attendance_finalization as attendance_finalization_service,
)
from app.modules.events.services import attendance_imports as attendance_imports_service
from app.modules.events.services import attendance_qr as attendance_qr_service
from app.modules.events.services import attendance_scans as attendance_scans_service
from app.modules.events.services import (
    certificate_templates as certificate_templates_service,
)
from app.modules.events.services import (
    event_change_requests as event_change_requests_service,
)
from app.modules.events.services import event_drafts as event_drafts_service
from app.modules.events.services import event_edit_notices as event_edit_notices_service
from app.modules.events.services import event_edits as event_edits_service
from app.modules.events.services import event_feedback as event_feedback_service
from app.modules.events.services import event_lifecycle as event_lifecycle_service
from app.modules.events.services import event_publishing as event_publishing_service
from app.modules.events.services import event_report_views as event_report_views_service
from app.modules.events.services import event_reports as event_reports_service
from app.modules.events.services import opportunities as opportunities_service
from app.modules.events.services import participants as participants_service
from app.modules.events.services import registrations as registrations_service
from app.modules.events.services import waitlist as waitlist_service


@pytest.fixture
def registration_context(monkeypatch):
    for module in (registrations_service, waitlist_service, event_publishing_service):
        monkeypatch.setattr(module, "schedule_conflict", AsyncMock(return_value=None))
    now = datetime.now(UTC)
    event_id, user_id = uuid.uuid4(), uuid.uuid4()
    event = SimpleNamespace(
        id=event_id,
        status="OPEN",
        published_at=now,
        cancelled_at=None,
        start_at=now + timedelta(hours=2),
        end_at=now + timedelta(hours=3),
        registration_closes_at=now + timedelta(hours=1),
        min_age=None,
        max_age=None,
        allowed_gender="ALL",
        capacity=10,
    )
    db = AsyncMock()
    db.get.return_value = SimpleNamespace(gender=SimpleNamespace(value="FEMALE"))
    db.scalar.return_value = 0
    get_event = AsyncMock(return_value=event)
    audience = AsyncMock(return_value=True)
    eligibility = AsyncMock(
        return_value=SimpleNamespace(
            eligible_for_participation=True,
            blocking_reasons=[],
            age=25,
            participation_basis="VOLUNTEER",
        )
    )
    existing = AsyncMock(return_value=None)
    monkeypatch.setattr(access_repo, "on_event_team", AsyncMock(return_value=False))
    for module in (
        event_drafts_service,
        event_reports_service,
        participants_service,
        opportunities_service,
        registrations_service,
        waitlist_service,
        attendance_finalization_service,
        attendance_scans_service,
        event_report_views_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(module, "get_event", get_event)
    for module in (opportunities_service, registrations_service, waitlist_service):
        monkeypatch.setattr(module, "volunteer_audience_matches", audience)
    monkeypatch.setattr(participants_service.eligibility, "calculate", eligibility)
    for module in (
        participants_service,
        opportunities_service,
        registrations_service,
        attendance_scans_service,
        event_feedback_service,
    ):
        monkeypatch.setattr(module, "user_event_registration", existing)
    return db, event, event_id, user_id, audience, eligibility, existing


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change,status",
    [
        ({"status": "DRAFT"}, 404),
        ({"published_at": None}, 404),
        ({"end_at": datetime(2020, 1, 1, tzinfo=UTC)}, 409),
        ({"registration_closes_at": datetime(2020, 1, 1, tzinfo=UTC)}, 409),
    ],
)
async def test_registration_requires_open_event_and_live_deadline(
    registration_context, change, status
):
    db, event, event_id, user_id, *_ = registration_context
    for field, value in change.items():
        setattr(event, field, value)
    with pytest.raises(HTTPException) as error:
        await registrations_service.register_for_event(db, event_id, user_id)
    assert error.value.status_code == status
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_registration_hides_events_outside_volunteer_audience(
    registration_context,
):
    db, _, event_id, user_id, audience, eligibility, _ = registration_context
    audience.return_value = False
    with pytest.raises(HTTPException) as error:
        await registrations_service.register_for_event(db, event_id, user_id)
    assert error.value.status_code == 404
    eligibility.assert_not_awaited()


@pytest.mark.asyncio
async def test_registration_reports_eligibility_blockers(registration_context):
    db, _, event_id, user_id, _, eligibility, _ = registration_context
    eligibility.return_value = SimpleNamespace(
        eligible_for_participation=False,
        blocking_reasons=["EMAIL_NOT_VERIFIED"],
        age=25,
    )
    with pytest.raises(HTTPException) as error:
        await registrations_service.register_for_event(db, event_id, user_id)
    assert error.value.status_code == 403
    assert error.value.detail["blocking_reasons"] == ["EMAIL_NOT_VERIFIED"]
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_event_team_cannot_register_as_participants(
    registration_context, monkeypatch
):
    db, _, event_id, user_id, _, eligibility, _ = registration_context
    monkeypatch.setattr(access_repo, "on_event_team", AsyncMock(return_value=True))
    with pytest.raises(HTTPException) as error:
        await registrations_service.register_for_event(db, event_id, user_id)
    assert error.value.status_code == 409
    eligibility.assert_not_awaited()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("restriction", ["age", "gender", "capacity"])
async def test_registration_enforces_personal_limits_and_capacity(
    registration_context, restriction
):
    db, event, event_id, user_id, _, _, _ = registration_context
    if restriction == "age":
        event.min_age = 26
    elif restriction == "gender":
        event.allowed_gender = "MALE"
    else:
        db.scalar.return_value = event.capacity
    with pytest.raises(HTTPException) as error:
        await registrations_service.register_for_event(db, event_id, user_id)
    assert error.value.status_code == (409 if restriction == "capacity" else 422)
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_repeated_registration_returns_existing_record_without_new_write(
    registration_context,
):
    db, _, event_id, user_id, _, _, existing = registration_context
    registration_id = uuid.uuid4()
    existing.return_value = SimpleNamespace(
        id=registration_id,
        event_id=event_id,
        status="REGISTERED",
        registered_at=datetime.now(UTC),
    )
    result = await registrations_service.register_for_event(db, event_id, user_id)
    assert result.id == registration_id
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancelled_registration_can_be_restored_without_old_attendance(
    registration_context,
    monkeypatch,
):
    capture = AsyncMock()
    for module in (
        event_drafts_service,
        event_reports_service,
        attendance_service,
        event_edits_service,
        registrations_service,
        waitlist_service,
        attendance_imports_service,
        attendance_finalization_service,
        attendance_scans_service,
        certificate_templates_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(module, "capture", capture)
    notify = AsyncMock()
    for module in (
        event_reports_service,
        event_edit_notices_service,
        registrations_service,
        waitlist_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(module, "notify_recipients", notify)
    db, event, event_id, user_id, _, _, existing = registration_context
    registration = SimpleNamespace(
        id=uuid.uuid4(),
        event_id=event_id,
        status="CANCELLED",
        attendance_status="PRESENT",
        registered_at=datetime.now(UTC) - timedelta(days=1),
        cancelled_at=datetime.now(UTC),
        cancellation_reason="Unavailable",
        check_in_at=datetime.now(UTC),
        check_out_at=datetime.now(UTC),
    )
    existing.return_value = registration
    event.title, event.timezone_name = "Clean-up", "Asia/Thimphu"

    result = await registrations_service.register_for_event(db, event_id, user_id)

    assert result.status == "REGISTERED"
    assert capture.await_args.kwargs["action"] == "EVENT_REGISTERED"
    assert registration.participation_basis == "VOLUNTEER"
    assert registration.attendance_status == "NOT_MARKED"
    assert registration.cancelled_at is None
    assert registration.cancellation_reason is None
    assert registration.check_in_at is None
    assert registration.check_out_at is None
    db.commit.assert_awaited_once()
    assert notify.await_args.args[1].type == "EVENT_REGISTERED"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        "not-json",
        json.dumps({"event_id": str(uuid.uuid4()), "action": "CHECK_IN"}),
        json.dumps(
            {
                "type": "VMIS_EVENT_ATTENDANCE",
                "version": 1,
                "event_id": str(uuid.uuid4()),
                "action": "DELETE",
            }
        ),
    ],
)
async def test_attendance_scan_rejects_invalid_qr_before_database_access(payload):
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await attendance_scans_service.scan_event_attendance(
            db, EventAttendanceScanInput(qr_payload=payload), uuid.uuid4()
        )
    assert error.value.status_code == 422
    db.scalar.assert_not_awaited()


@pytest.mark.asyncio
async def test_attendance_scan_requires_existing_registration(monkeypatch):
    now = datetime.now(UTC)
    event_id = uuid.uuid4()
    for module in (
        event_drafts_service,
        event_reports_service,
        participants_service,
        opportunities_service,
        registrations_service,
        waitlist_service,
        attendance_finalization_service,
        attendance_scans_service,
        event_report_views_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(
            module,
            "get_event",
            AsyncMock(
                return_value=SimpleNamespace(
                    id=event_id,
                    published_at=now,
                    status="OPEN",
                    cancelled_at=None,
                    sessions=[],
                    start_at=now - timedelta(minutes=30),
                    end_at=now + timedelta(minutes=30),
                )
            ),
        )
    db = AsyncMock()
    db.scalar.return_value = None
    payload = json.dumps(
        {
            "type": "VMIS_EVENT_ATTENDANCE",
            "version": 1,
            "event_id": str(event_id),
            "action": "CHECK_IN",
        }
    )
    with pytest.raises(HTTPException) as error:
        await attendance_scans_service.scan_event_attendance(
            db, EventAttendanceScanInput(qr_payload=payload), uuid.uuid4()
        )
    assert error.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("payload_format", ["json", "compact_url", "legacy_url"])
async def test_registered_volunteer_can_scan_check_in(monkeypatch, payload_format):
    now = datetime.now(UTC)
    event_id, user_id = uuid.uuid4(), uuid.uuid4()
    for module in (
        event_drafts_service,
        event_reports_service,
        participants_service,
        opportunities_service,
        registrations_service,
        waitlist_service,
        attendance_finalization_service,
        attendance_scans_service,
        event_report_views_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(
            module,
            "get_event",
            AsyncMock(
                return_value=SimpleNamespace(
                    id=event_id,
                    title="Cleanup",
                    published_at=now,
                    status="OPEN",
                    cancelled_at=None,
                    sessions=[],
                    start_at=now - timedelta(minutes=30),
                    end_at=now + timedelta(minutes=30),
                )
            ),
        )
    capture = AsyncMock()
    for module in (
        event_drafts_service,
        event_reports_service,
        attendance_service,
        event_edits_service,
        registrations_service,
        waitlist_service,
        attendance_imports_service,
        attendance_finalization_service,
        attendance_scans_service,
        certificate_templates_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(module, "capture", capture)
    registration = SimpleNamespace(
        id=uuid.uuid4(),
        check_in_at=None,
        check_out_at=None,
        attendance_status="NOT_MARKED",
        attendance_review_required=False,
        attendance_review_resolved=False,
    )
    db = AsyncMock()
    db.scalar.return_value = registration
    payload = json.dumps(
        {
            "type": "VMIS_EVENT_ATTENDANCE",
            "version": 1,
            "event_id": str(event_id),
            "action": "CHECK_IN",
        }
    )
    if payload_format != "json":
        for module in (
            event_edit_notices_service,
            registrations_service,
            waitlist_service,
            attendance_qr_service,
            attendance_scans_service,
        ):
            monkeypatch.setattr(
                module,
                "get_settings",
                lambda: SimpleNamespace(frontend_url="https://vmis.example"),
            )
        token = (
            base64.urlsafe_b64encode(
                bytes([2]) + event_id.bytes
                if payload_format == "compact_url"
                else payload.encode()
            )
            .decode("ascii")
            .rstrip("=")
        )
        query = "a" if payload_format == "compact_url" else "attendance"
        payload = (
            f"https://vmis.example/dashboard/volunteer-events/{event_id}"
            f"?{query}={token}"
        )

    result = await attendance_scans_service.scan_event_attendance(
        db, EventAttendanceScanInput(qr_payload=payload), user_id
    )

    assert result.event_id == event_id
    assert capture.await_args.kwargs["entity_id"] == registration.id
    assert result.action == "CHECK_IN"
    assert result.attendance_status == "NOT_MARKED"
    assert result.check_in_at is not None
    assert registration.attendance_updated_by_user_id == user_id
    db.commit.assert_awaited_once()
