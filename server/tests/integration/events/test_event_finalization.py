"""Event settings and automatic record finalization against migrated PostgreSQL."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from sqlalchemy import select

from app.modules.audit.models import AuditLog
from app.modules.audit.services.ingestion import drain_batch
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventRegistration, EventSettings
from app.modules.events.services.attendance_finalization import (
    finalize_due_event_attendance,
)
from app.modules.events.services.settings import finalize_due_events
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def events(files_api, monkeypatch):
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = workflow["db"]
        event_type = EventType(name=f"Finalization {uuid.uuid4()}", is_active=True)
        db.add(event_type)
        await db.commit()
        workflow["event_type"] = event_type.id
        yield workflow


async def _event(w, *, ended_days_ago, **overrides):
    now = datetime.now(UTC)
    end = now - timedelta(days=ended_days_ago)
    event = Event(
        **(
            {
                "title": "Finished community activity",
                "event_type_id": w["event_type"],
                "created_by_user_id": w["users"]["admin"],
                "status": "COMPLETED",
                "published_at": end - timedelta(days=3),
                "start_at": end - timedelta(hours=2),
                "end_at": end,
                "registration_closes_at": end - timedelta(days=1),
                "completed_at": end,
                "attendance_finalized_at": end,
            }
            | overrides
        )
    )
    w["db"].add(event)
    await w["db"].commit()
    return event


async def test_admins_manage_event_settings_with_versions(events):
    w = events
    defaults = await flows.call(w, "GET", "/events/settings")
    assert defaults == {
        "auto_finalize_enabled": True,
        "auto_finalize_after_days": 14,
        "minimum_gap_minutes": 60,
        "admins_earn_service_hours": False,
        "version": 0,
        "updated_at": None,
    }
    body = {"auto_finalize_enabled": True, "auto_finalize_after_days": 30}
    saved = await flows.call(w, "PUT", "/events/settings", {**body, "version": 0})
    assert (saved["auto_finalize_after_days"], saved["version"]) == (30, 1)
    # A second editor still holding version 0 must reload first.
    await flows.call(w, "PUT", "/events/settings", {**body, "version": 0}, expected=409)
    await flows.call(
        w,
        "PUT",
        "/events/settings",
        {**body, "auto_finalize_after_days": 91, "version": 1},
        expected=422,
    )
    for method, payload in (("GET", None), ("PUT", {**body, "version": 1})):
        await flows.call(
            w, method, "/events/settings", payload, as_user="volunteer", expected=403
        )
    row = await w["db"].get(EventSettings, 1, populate_existing=True)
    assert row.updated_by_user_id == w["users"]["admin"]
    await w["db"].commit()
    await drain_batch(w["db"])
    audit = await w["db"].scalar(
        select(AuditLog).where(AuditLog.entity_type == "event_settings")
    )
    assert audit.changes == {
        "before": {"auto_finalize_after_days": 14},
        "after": {"auto_finalize_after_days": 30},
        "version": 1,
    }


async def test_completed_events_are_finalized_after_the_waiting_period(events):
    w = events
    db = w["db"]
    due = await _event(w, ended_days_ago=15)
    recent = await _event(w, ended_days_ago=3)
    cancelled = await _event(
        w, ended_days_ago=20, status="CANCELLED", cancelled_at=datetime.now(UTC)
    )
    waiting_review = await _event(w, ended_days_ago=20)
    db.add(
        EventRegistration(
            event_id=waiting_review.id,
            volunteer_user_id=w["users"]["volunteer"],
            attendance_status="NOT_MARKED",
            attendance_review_required=True,
        )
    )
    await db.commit()

    assert await finalize_due_events(db) == 1
    assert await finalize_due_events(db) == 0
    for event, status in (
        (due, "ARCHIVED"),
        (recent, "COMPLETED"),
        (cancelled, "CANCELLED"),
        (waiting_review, "COMPLETED"),
    ):
        await db.refresh(event)
        assert event.status == status, event.title
    assert due.archived_at is not None
    await db.commit()
    await drain_batch(db)
    audit = await db.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "event", AuditLog.entity_id == due.id
        )
    )
    assert audit.actor_user_id is None and audit.action == "FINALIZED"
    assert audit.changes == {
        "automatic": True,
        "after_days": 14,
        "from": "COMPLETED",
        "to": "ARCHIVED",
    }

    # A shorter waiting period picks up the recent event; turning it off stops all.
    await flows.call(
        w,
        "PUT",
        "/events/settings",
        {"auto_finalize_enabled": False, "auto_finalize_after_days": 2, "version": 0},
    )
    assert await finalize_due_events(db) == 0
    await flows.call(
        w,
        "PUT",
        "/events/settings",
        {"auto_finalize_enabled": True, "auto_finalize_after_days": 2, "version": 1},
    )
    assert await finalize_due_events(db) == 1
    await db.refresh(recent)
    assert recent.status == "ARCHIVED"


async def test_automatic_completion_is_recorded_once_as_the_system(events):
    db = events["db"]
    event = await _event(
        events,
        ended_days_ago=1,
        status="OPEN",
        completed_at=None,
        attendance_finalized_at=None,
    )
    assert await finalize_due_event_attendance(db) == 1
    assert await finalize_due_event_attendance(db) == 0
    await drain_batch(db)
    [audit] = (
        await db.scalars(select(AuditLog).where(AuditLog.entity_id == event.id))
    ).all()
    assert audit.action == "EVENT_COMPLETED" and audit.actor_user_id is None
    assert audit.actor_snapshot["name"] == "Event completion"
    assert audit.changes == {
        "before": {"status": "OPEN"},
        "after": {"status": "COMPLETED"},
    }


async def test_manual_finalizing_is_for_completed_events_only(events):
    w = events
    cancelled = await _event(
        w, ended_days_ago=1, status="CANCELLED", cancelled_at=datetime.now(UTC)
    )
    await flows.call(w, "POST", f"/events/{cancelled.id}/archive", expected=409)
    completed = await _event(w, ended_days_ago=1)
    finalized = await flows.call(w, "POST", f"/events/{completed.id}/archive")
    assert finalized["status"] == "ARCHIVED"
    await w["db"].commit()
    await drain_batch(w["db"])
    audit = await w["db"].scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "event", AuditLog.entity_id == completed.id
        )
    )
    assert audit.actor_user_id == w["users"]["admin"]
    assert audit.changes == {"automatic": False, "from": "COMPLETED", "to": "ARCHIVED"}
