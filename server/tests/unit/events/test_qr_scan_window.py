"""Volunteer QR scan windows, independent of the database."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.events.services import attendance as attendance_service
from app.modules.events.services import (
    attendance_finalization as attendance_finalization_service,
)
from app.modules.events.services import attendance_imports as attendance_imports_service
from app.modules.events.services import attendance_qr as attendance_qr_service
from app.modules.events.services import attendance_records as attendance_records_service
from app.modules.events.services import attendance_scans as attendance_scans_service
from app.modules.events.services import (
    event_change_requests as event_change_requests_service,
)
from app.modules.events.services import event_draft_fields as event_draft_fields_service
from app.modules.events.services import event_drafts as event_drafts_service
from app.modules.events.services import event_edits as event_edits_service
from app.modules.events.services import event_feedback as event_feedback_service
from app.modules.events.services import event_lifecycle as event_lifecycle_service
from app.modules.events.services import event_publishing as event_publishing_service
from app.modules.events.services import event_report_views as event_report_views_service
from app.modules.events.services import event_reports as event_reports_service
from app.modules.events.services import event_status as event_status_service
from app.modules.events.services import opportunities as opportunities_service
from app.modules.events.services import participation as participation_service
from app.modules.events.services import registrations as registrations_service
from app.modules.events.services import waitlist as waitlist_service


@pytest.mark.asyncio
@pytest.mark.parametrize("daily", [False, True])
@pytest.mark.parametrize(
    "action, minutes, status, reviewed, allowed",
    [
        ("CHECK_IN", -60, "OPEN", False, False),
        ("CHECK_IN", -31, "OPEN", False, False),
        ("CHECK_IN", -30, "OPEN", False, True),
        ("CHECK_OUT", -61, "OPEN", False, False),
        ("CHECK_OUT", -30, "OPEN", False, True),
        ("CHECK_IN", 60, "OPEN", False, True),
        ("CHECK_IN", 61, "OPEN", False, False),
        ("CHECK_OUT", 240, "COMPLETED", False, True),
        ("CHECK_OUT", 241, "OPEN", False, False),
        ("CHECK_OUT", 90, "COMPLETED", True, False),
        ("CHECK_OUT", 90, "ARCHIVED", False, False),
    ],
)
async def test_volunteer_scan_window(
    monkeypatch, daily, action, minutes, status, reviewed, allowed
):
    start = datetime(2026, 12, 25, 8, tzinfo=UTC)
    now = start + timedelta(minutes=minutes)
    for module in (
        event_draft_fields_service,
        event_drafts_service,
        event_reports_service,
        attendance_service,
        event_edits_service,
        opportunities_service,
        registrations_service,
        waitlist_service,
        attendance_imports_service,
        attendance_finalization_service,
        attendance_qr_service,
        attendance_scans_service,
        event_report_views_service,
        event_feedback_service,
        participation_service,
        event_lifecycle_service,
        event_status_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(module, "datetime", SimpleNamespace(now=lambda tz: now))
    for module in (
        attendance_service,
        attendance_imports_service,
        attendance_records_service,
        attendance_scans_service,
    ):
        monkeypatch.setattr(module, "sync_session_attendance_summary", AsyncMock())
    schedule = SimpleNamespace(
        id=uuid.uuid4(), start_at=start, end_at=start + timedelta(hours=1)
    )
    event = SimpleNamespace(
        status=status,
        start_at=start - timedelta(days=1) if daily else start,
        end_at=schedule.end_at,
    )
    row = SimpleNamespace(
        id=uuid.uuid4(),
        check_in_at=start - timedelta(hours=1) if action == "CHECK_OUT" else None,
        check_out_at=None,
        attendance_review_required=status == "COMPLETED" and not reviewed,
        attendance_review_resolved=reviewed,
        attendance_status="PRESENT" if reviewed else "NOT_MARKED",
    )
    session_row = event_draft_fields_service.EventSessionAttendance(
        check_in_at=row.check_in_at,
        attendance_status=row.attendance_status,
        attendance_review_required=row.attendance_review_required,
    )
    db = SimpleNamespace(scalar=AsyncMock(return_value=session_row))
    scan = attendance_scans_service.record_attendance_scan(
        db,
        event,
        row,
        schedule if daily else None,
        action,
        uuid.uuid4(),
        self_scan=True,
    )
    if not allowed:
        with pytest.raises(HTTPException) as error:
            await scan
        assert error.value.status_code == 409
        return
    attendance, changed = await scan
    assert changed
    if action == "CHECK_OUT":
        assert attendance.check_out_at == now
        assert attendance.attendance_review_required
    else:
        assert attendance.check_in_at == now
