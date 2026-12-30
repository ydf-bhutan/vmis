"""Event drafts stay private to their creator, against migrated PostgreSQL."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from sqlalchemy import select

from app.modules.audit.ingestion import drain_batch
from app.modules.audit.models import AuditLog
from app.modules.event_types.models import EventType
from app.modules.events.models import Event
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.service_hours.models import CoordinatorServiceContribution
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def events(files_api, monkeypatch):
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = workflow["db"]
        event_type = EventType(name=f"Drafts {uuid.uuid4()}", is_active=True)
        db.add(event_type)
        # A second administrator: seeing every event must not reveal their drafts.
        admin_role = await db.scalar(select(Role).where(Role.code == "ADMIN"))
        await assign_account_role(db, workflow["users"]["applicant"], admin_role)
        await db.commit()
        workflow["event_type"] = event_type.id
        yield workflow


async def _event(w, owner: str, *, status="DRAFT", title=None):
    start = datetime.now(UTC) + timedelta(days=10)
    event = Event(
        title=title or f"{owner} {status.lower()} event",
        event_type_id=w["event_type"],
        created_by_user_id=w["users"][owner],
        status=status,
        start_at=start,
        end_at=start + timedelta(hours=3),
        registration_closes_at=start - timedelta(days=1),
        published_at=None if status == "DRAFT" else datetime.now(UTC),
    )
    w["db"].add(event)
    await w["db"].commit()
    return event


async def _titles(w, as_user, query=""):
    rows = await flows.call(w, "GET", f"/events?page_size=100{query}", as_user=as_user)
    return {row["title"] for row in rows}


async def test_drafts_are_hidden_from_other_administrators(events):
    w = events
    theirs = await _event(w, "applicant", title="Their unfinished plan")
    mine = await _event(w, "admin", title="My unfinished plan")
    published = await _event(w, "applicant", status="OPEN", title="Their open event")

    seen = await _titles(w, "admin")
    assert {mine.title, published.title} <= seen
    assert theirs.title not in seen
    assert theirs.title not in await _titles(w, "admin", "&status=DRAFT")
    assert theirs.title in await _titles(w, "applicant", "&status=DRAFT")

    for path in (f"/events/{theirs.id}", f"/events/{theirs.id}/feedback/summary"):
        await flows.call(w, "GET", path, expected=404)
    await flows.call(w, "GET", f"/events/{theirs.id}", as_user="applicant")
    # Nor can another administrator change, publish or delete it.
    await flows.call(w, "POST", f"/events/{theirs.id}/publish", expected=404)
    await flows.call(w, "DELETE", f"/events/{theirs.id}", expected=404)

    start = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    end = (datetime.now(UTC) + timedelta(days=20)).isoformat()
    calendar = await flows.call(
        w,
        "GET",
        f"/events/calendar?range_start={start.replace('+', '%2B')}&range_end={end.replace('+', '%2B')}",
    )
    calendar_titles = {row["title"] for row in calendar}
    assert mine.title in calendar_titles and theirs.title not in calendar_titles

    summary = await flows.call(w, "GET", "/events/summary")
    owner_summary = await flows.call(w, "GET", "/events/summary", as_user="applicant")
    # Each administrator counts their own draft and the published event only.
    assert summary["total"] == owner_summary["total"] == 2

    # Once submitted or published, the event is visible to everyone who sees all.
    theirs.status = "OPEN"
    await w["db"].commit()
    assert theirs.title in await _titles(w, "admin")


async def test_my_events_view_limits_the_list_and_counts(events):
    w = events
    mine = await _event(w, "admin", status="OPEN", title="Event I run")
    other = await _event(w, "applicant", status="OPEN", title="Event someone else runs")

    everything = await _titles(w, "admin")
    assert {mine.title, other.title} <= everything
    assert await _titles(w, "admin", "&scope=mine") == {mine.title}

    all_summary = await flows.call(w, "GET", "/events/summary")
    my_summary = await flows.call(w, "GET", "/events/summary?scope=mine")
    assert (all_summary["total"], my_summary["total"]) == (2, 1)
    await flows.call(w, "GET", "/events?scope=everyone", expected=422)


async def test_deleting_an_account_removes_its_private_drafts(events):
    w = events
    db = w["db"]
    owner = "other_applicant"
    private = await _event(w, owner, title="Never finished")
    shared = await _event(w, owner, title="Shared draft")
    published = await _event(w, owner, status="OPEN", title="Published activity")
    db.add(
        CoordinatorServiceContribution(
            event_id=shared.id, user_id=w["users"]["admin"], manages_event=True
        )
    )
    await db.commit()

    response = await w["client"].request(
        "DELETE",
        flows.BASE + f"/users/{w['users'][owner]}",
        json={
            "confirmation_email": f"{owner}@workflow.example.com",
            "reason": "Left the programme",
        },
        headers=w["headers"]["admin"],
    )
    assert response.status_code == 204, response.text

    remaining = set(
        await db.scalars(
            select(Event.id).where(Event.id.in_([private.id, shared.id, published.id]))
        )
    )
    # The co-managed draft and published history are kept.
    assert remaining == {shared.id, published.id}
    await db.commit()
    await drain_batch(db)
    audit = await db.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "event", AuditLog.entity_id == private.id
        )
    )
    assert audit.action == "DELETED"
    assert audit.changes == {"before": {"status": "DRAFT"}, "after": None}
    assert audit.reason_code == "CREATOR_ACCOUNT_DELETED"
    assert audit.target_snapshot["name"] == private.title


async def test_seeing_every_event_needs_its_own_permission(events):
    w, db = events, events["db"]
    theirs = await _event(w, "applicant", status="OPEN", title="Another organizer")
    role = Role(code=f"T_{uuid.uuid4().hex}", name=f"Events {uuid.uuid4().hex}")
    grants = {
        permission.code: permission.id
        for permission in await db.scalars(
            select(Permission).where(
                Permission.code.in_(["events.organize", "events.administer"])
            )
        )
    }
    role.permissions = [RolePermission(permission_id=grants["events.organize"])]
    db.add(role)
    await db.flush()
    await assign_account_role(db, w["users"]["other_applicant"], role)
    await db.commit()

    path = f"/events/{theirs.id}"
    assert theirs.title not in await _titles(w, "other_applicant")
    await flows.call(w, "GET", path, as_user="other_applicant", expected=404)

    db.add(RolePermission(role_id=role.id, permission_id=grants["events.administer"]))
    await db.commit()
    # The next request sees the change, without signing in again.
    assert theirs.title in await _titles(w, "other_applicant")
    await flows.call(w, "GET", path, as_user="other_applicant")
