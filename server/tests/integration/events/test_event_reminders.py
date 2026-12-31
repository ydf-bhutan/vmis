"""Reminders reach late registrants and share one email per day of events."""

import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.modules.emails.models import EmailJob
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventFeedback, EventRegistration
from app.modules.events.services.reminders import invite_event_feedback
from app.modules.events.services.reminders import (
    send_upcoming_attendance_scan_reminders as remind,
)
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.seeders.seed_bhutan_locations import seed as seed_geography
from tests.support import onboarding as flows
from tests.support.email import config

pytestmark = flows.pytestmark
SETTINGS = config(email_from_address="sender@example.com")


@pytest_asyncio.fixture
async def w(files_api, monkeypatch):
    await seed_geography(files_api[1])
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        kind = EventType(name=f"Community activity {uuid.uuid4()}", is_active=True)
        workflow["db"].add(kind)
        await workflow["db"].commit()
        workflow["event_type"] = kind.id
        yield workflow


def at(hour):
    """A Bhutan-time hour on the day after tomorrow."""
    day = datetime.now(ZoneInfo("Asia/Thimphu")) + timedelta(days=2)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0).astimezone(UTC)


async def event(w, title, hour):
    row = Event(
        title=title,
        event_type_id=w["event_type"],
        status="OPEN",
        published_at=datetime.now(UTC),
        start_at=at(hour),
        end_at=at(hour) + timedelta(hours=1),
        created_by_user_id=w["users"]["admin"],
    )
    w["db"].add(row)
    await w["db"].commit()
    return row


async def register(w, row, user="volunteer"):
    place = EventRegistration(event_id=row.id, volunteer_user_id=w["users"][user])
    w["db"].add(place)
    await w["db"].commit()
    return place


async def emails(w, user="volunteer"):
    return list(
        await w["db"].scalars(
            select(EmailJob)
            .where(
                EmailJob.template_name == "EVENT_REMINDER",
                EmailJob.recipient_user_id == w["users"][user],
            )
            .order_by(EmailJob.created_at)
        )
    )


async def test_same_day_events_share_one_email(w):
    morning = await event(w, "Morning clean-up", 9)
    evening = await event(w, "Evening talk", 18)
    place = await register(w, morning)
    await register(w, evening)
    # The evening event is more than 24 hours away, but on the same day.
    due = at(9) - timedelta(hours=23)
    assert await remind(w["db"], current_time=due - timedelta(hours=2)) == 0
    assert await remind(w["db"], current_time=due) == 1
    assert await remind(w["db"], current_time=at(18) - timedelta(hours=1)) == 0
    (job,) = await emails(w)
    message = await render(w["db"], job, SETTINGS)
    assert message["Subject"] == "You have 2 events coming up"
    text = message.get_body(preferencelist=("plain",)).get_content()
    assert "Morning clean-up" in text and "Evening talk" in text
    receipts = list(
        await w["db"].scalars(
            select(NotificationReceipt).where(
                NotificationReceipt.user_id == w["users"]["volunteer"],
                NotificationReceipt.email_job_id == job.id,
            )
        )
    )
    assert len(receipts) == 2 and all(row.in_app for row in receipts)

    place.status = "CANCELLED"
    await w["db"].commit()
    message = await render(w["db"], job, SETTINGS)
    assert message["Subject"] == "Reminder: Evening talk"
    evening.status, evening.cancelled_at = "CANCELLED", datetime.now(UTC)
    await w["db"].commit()
    with pytest.raises(SuppressedEmail, match="REMINDER_NOT_CURRENT"):
        await render(w["db"], job, SETTINGS)


async def test_late_registrant_gets_a_reminder_with_current_details(w):
    row = await event(w, "Clean-up", 9)
    await register(w, row)
    due = at(9) - timedelta(hours=20)
    assert await remind(w["db"], current_time=due) == 1
    row.title, row.start_at = "Renamed clean-up", at(10)
    row.end_at = at(11)
    await w["db"].commit()
    await register(w, row, "other_volunteer")
    assert await remind(w["db"], current_time=due + timedelta(hours=5)) == 1
    assert len(await emails(w)) == 1
    (late,) = await emails(w, "other_volunteer")
    assert (await render(w["db"], late, SETTINGS))["Subject"] == (
        "Reminder: Renamed clean-up"
    )
    stored = await w["db"].get(
        NotificationMessage, uuid.UUID(late.context["message_ids"][0])
    )
    assert stored.expires_at == at(10) and "Renamed clean-up" in stored.body


async def test_long_titles_and_channel_preferences(w):
    row = await event(w, "T" * 255, 9)
    await register(w, row)
    await register(w, row, "other_volunteer")
    w["db"].add_all(
        [
            NotificationPreference(
                user_id=w["users"]["volunteer"],
                category="EVENT",
                in_app=True,
                email=False,
            ),
            NotificationPreference(
                user_id=w["users"]["other_volunteer"],
                category="EVENT",
                in_app=False,
                email=False,
            ),
        ]
    )
    await w["db"].commit()
    due = at(9) - timedelta(hours=20)
    assert await remind(w["db"], current_time=due) == 1
    assert await remind(w["db"], current_time=due) == 0
    assert not await emails(w) and not await emails(w, "other_volunteer")


async def finished(w, title, *, days=1):
    row = await event(w, title, 9)
    row.end_at = datetime.now(UTC) - timedelta(days=days)
    row.start_at = row.end_at - timedelta(hours=2)
    row.status, row.attendance_finalized_at = "COMPLETED", datetime.now(UTC)
    await w["db"].commit()
    return row


async def attend(w, row, user, **values):
    place = await register(w, row, user)
    values = {
        "attendance_status": "PRESENT",
        "attendance_review_resolved": True,
        **values,
    }
    for name, value in values.items():
        setattr(place, name, value)
    await w["db"].commit()
    return place


async def invited(w):
    return list(
        await w["db"].scalars(
            select(NotificationReceipt.user_id)
            .join(NotificationMessage)
            .where(NotificationMessage.type == "EVENT_FEEDBACK_OPEN")
        )
    )


async def test_only_volunteers_who_attended_are_asked_for_feedback(w):
    row = await finished(w, "Clean-up")
    await attend(w, row, "volunteer")
    late = await attend(
        w,
        row,
        "other_volunteer",
        attendance_status="NOT_MARKED",
        attendance_review_required=True,
        attendance_review_resolved=False,
    )
    await attend(w, row, "applicant", attendance_status="ABSENT")
    done = await attend(w, row, "other_applicant")
    w["db"].add(
        EventFeedback(
            event_id=row.id, volunteer_user_id=done.volunteer_user_id, content="Good"
        )
    )
    await w["db"].commit()
    assert await invite_event_feedback(w["db"]) == 1
    assert await invited(w) == [w["users"]["volunteer"]]
    assert await invite_event_feedback(w["db"]) == 0

    # Attendance confirmed later, after the event was renamed.
    row.title = "Renamed clean-up"
    late.attendance_status = "PRESENT"
    late.attendance_review_required, late.attendance_review_resolved = False, True
    await w["db"].commit()
    assert await invite_event_feedback(w["db"]) == 1
    assert set(await invited(w)) == {
        w["users"]["volunteer"],
        w["users"]["other_volunteer"],
    }


async def test_feedback_is_not_requested_for_old_cancelled_or_muted_events(w):
    await attend(w, await finished(w, "Long ago", days=20), "volunteer")
    cancelled = await finished(w, "Cancelled")
    await attend(w, cancelled, "volunteer")
    cancelled.status, cancelled.cancelled_at = "CANCELLED", datetime.now(UTC)
    await attend(w, await finished(w, "Muted"), "other_volunteer")
    w["db"].add(
        NotificationPreference(
            user_id=w["users"]["other_volunteer"], category="EVENT", in_app=False
        )
    )
    await w["db"].commit()
    assert await invite_event_feedback(w["db"]) == 0
