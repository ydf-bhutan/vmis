"""Closing and reopening event registration, against migrated PostgreSQL."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.modules.audit.ingestion import drain_batch
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventRegistration
from app.modules.onboarding.models.audit_log import AuditLog
from app.scripts import seed_test_events
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def events(files_api, monkeypatch):
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = workflow["db"]
        event_type = EventType(name=f"Registration {uuid.uuid4()}", is_active=True)
        db.add(event_type)
        await db.commit()
        workflow["event_type"] = event_type.id
        yield workflow


async def _open_event(
    w, *, starts_in=timedelta(days=3), closes_before=timedelta(hours=2)
):
    start = datetime.now(UTC) + starts_in
    event = Event(
        title="Neighbourhood clean-up",
        event_type_id=w["event_type"],
        created_by_user_id=w["users"]["admin"],
        status="OPEN",
        published_at=datetime.now(UTC),
        start_at=start,
        end_at=start + timedelta(hours=3),
        registration_closes_at=start - closes_before,
    )
    w["db"].add(event)
    await w["db"].commit()
    return event


async def test_registration_closes_early_and_reopens_to_the_original_deadline(events):
    w = events
    db = w["db"]
    event = await _open_event(w)
    original = event.registration_closes_at
    db.add(
        EventRegistration(event_id=event.id, volunteer_user_id=w["users"]["volunteer"])
    )
    await db.commit()

    closed = await flows.call(w, "POST", f"/events/{event.id}/registration/close")
    assert datetime.fromisoformat(closed["registration_closes_at"]) <= datetime.now(UTC)
    assert (
        datetime.fromisoformat(closed["registration_scheduled_closes_at"]) == original
    )
    # Closing twice is refused, and volunteers can no longer register.
    await flows.call(w, "POST", f"/events/{event.id}/registration/close", expected=409)
    registered = await db.scalar(
        select(EventRegistration.status).where(EventRegistration.event_id == event.id)
    )
    assert registered == "REGISTERED"

    reopened = await flows.call(w, "POST", f"/events/{event.id}/registration/reopen")
    assert datetime.fromisoformat(reopened["registration_closes_at"]) == original
    assert reopened["registration_scheduled_closes_at"] is None
    await flows.call(w, "POST", f"/events/{event.id}/registration/reopen", expected=409)

    await db.commit()
    await drain_batch(db)
    actions = list(
        await db.scalars(
            select(AuditLog.action)
            .where(AuditLog.entity_type == "event", AuditLog.entity_id == event.id)
            .order_by(AuditLog.created_at)
        )
    )
    assert actions == ["REGISTRATION_CLOSED", "REGISTRATION_REOPENED"]


async def test_registration_changes_are_for_upcoming_published_events(events):
    w = events
    db = w["db"]
    draft = await _open_event(w)
    draft.status = "DRAFT"
    draft.published_at = None
    await db.commit()
    await flows.call(w, "POST", f"/events/{draft.id}/registration/close", expected=409)

    started = await _open_event(
        w, starts_in=timedelta(hours=-1), closes_before=timedelta(hours=1)
    )
    await flows.call(
        w, "POST", f"/events/{started.id}/registration/close", expected=409
    )

    event = await _open_event(w)
    await flows.call(
        w,
        "POST",
        f"/events/{event.id}/registration/close",
        as_user="volunteer",
        expected=403,
    )


async def test_test_events_cover_each_stage(events):
    w = events
    created, registrations = await seed_test_events.seed(w["db"], volunteer_limit=5)
    assert created == len(seed_test_events.STAGES)
    rows = list(
        await w["db"].scalars(
            select(Event).where(Event.title.like("[Test]%")).order_by(Event.start_at)
        )
    )
    now = datetime.now(UTC)
    assert [row.status for row in rows] == ["OPEN"] * created
    assert rows[-1].start_at > now > rows[0].end_at  # Ended ones and a future one.
    assert all(row.registration_closes_at <= row.start_at for row in rows)
    # Every enrolled volunteer is registered for the three events that started.
    volunteers = await seed_test_events._volunteers(w["db"], 5)
    assert volunteers and registrations == 3 * len(volunteers)
    review = await w["db"].scalar(
        select(EventRegistration).where(
            EventRegistration.attendance_review_required.is_(True)
        )
    )
    assert review is not None and review.check_in_at is not None


async def test_test_events_refuse_production(monkeypatch):
    settings = type("Settings", (), {"app_env": "production"})()
    monkeypatch.setattr(seed_test_events, "get_settings", lambda: settings)
    with pytest.raises(SystemExit, match="production"):
        await seed_test_events.main_async(None, 5)
