"""Volunteer QR scan windows, independent of the database."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.events.services import events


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
    monkeypatch.setattr(events, "datetime", SimpleNamespace(now=lambda tz: now))
    monkeypatch.setattr(events, "_sync_session_attendance_summary", AsyncMock())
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
    session_row = events.EventSessionAttendance(
        check_in_at=row.check_in_at,
        attendance_status=row.attendance_status,
        attendance_review_required=row.attendance_review_required,
    )
    db = SimpleNamespace(scalar=AsyncMock(return_value=session_row))
    scan = events._record_attendance_scan(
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
