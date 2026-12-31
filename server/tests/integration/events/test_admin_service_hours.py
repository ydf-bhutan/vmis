"""The event setting that lets administrators earn hours and badges."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest_asyncio
from sqlalchemy import func, select, update

from app.modules.badge_rules.models import RecognitionLevel, RecognitionRule
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventRegistration
from app.modules.reports.repositories.activity import activity_summary
from app.modules.reports.repositories.queries import ReportScope
from app.modules.reports.schemas.report import ReportFilters
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.service_hours.models import ServiceHourRecord, VolunteerAward
from app.modules.service_hours.services.badge_awards import award_service_hour_badges
from app.modules.service_hours.services.directory import directory_hours
from app.modules.users.models import User
from app.modules.volunteers.repositories.person_filters import (
    verified_participation_hours,
)
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def service(files_api, monkeypatch):
    """An administrator for 60 days who volunteered before that."""
    async for w in flows.workflow.__wrapped__(files_api, monkeypatch):
        db, admin = w["db"], w["users"]["admin"]
        now = datetime.now(UTC)
        w["now"], w["marker"] = now, uuid.uuid4().hex[:12]
        event_type = EventType(name=f"Admin hours {w['marker']}", is_active=True)
        db.add(event_type)
        await db.flush()
        w["event_type"] = event_type.id
        await db.execute(
            update(UserRole)
            .where(UserRole.user_id == admin)
            .values(assigned_at=now - timedelta(days=60))
        )
        for name, threshold in (("Five", 5), ("Ten", 10)):
            level = RecognitionLevel(
                code=f"{name}_{w['marker']}".upper(),
                name=f"{name} {w['marker']}",
                display_order=1,
            )
            db.add(level)
            await db.flush()
            db.add(
                RecognitionRule(
                    recognition_level_id=level.id,
                    eligible_user_type="VOLUNTEER",
                    measurement_type="VERIFIED_VOLUNTEER_HOURS",
                    threshold_value=threshold,
                    award_method="AUTOMATIC",
                    effective_at=now - timedelta(days=365),
                )
            )
        w["before"] = await _attended(w, 90, 5, "admin")
        w["during"] = await _attended(w, 10, 3, "admin", basis="STAFF")
        w["created"] = await _attended(w, 5, 4, "volunteer", creator="admin")
        await db.commit()
        yield w


async def _attended(w, days_ago, hours, who, *, creator="other_volunteer", basis=None):
    db, start = w["db"], w["now"] - timedelta(days=days_ago)
    event = Event(
        title=f"Event {days_ago} {w['marker']}",
        event_type_id=w["event_type"],
        created_by_user_id=w["users"][creator],
        status="COMPLETED",
        published_at=start - timedelta(days=5),
        start_at=start,
        end_at=start + timedelta(hours=hours),
        registration_closes_at=start - timedelta(hours=2),
        service_hours=Decimal(hours),
    )
    db.add(event)
    await db.flush()
    registration = EventRegistration(
        event_id=event.id,
        volunteer_user_id=w["users"][who],
        status="REGISTERED",
        attendance_status="PRESENT",
        participation_basis=basis or "VOLUNTEER",
    )
    db.add(registration)
    await db.flush()
    db.add(
        ServiceHourRecord(
            registration_id=registration.id,
            event_id=event.id,
            volunteer_user_id=registration.volunteer_user_id,
            hours=Decimal(hours),
            source="EVENT_CREDIT",
            status="VERIFIED",
            reviewed_at=w["now"],
        )
    )
    return event.id, registration.id


async def _set(w, value):
    current = await flows.call(w, "GET", "/events/settings")
    saved = await flows.call(
        w,
        "PUT",
        "/events/settings",
        {
            "auto_finalize_enabled": current["auto_finalize_enabled"],
            "auto_finalize_after_days": current["auto_finalize_after_days"],
            "version": current["version"],
            "admins_earn_service_hours": value,
        },
    )
    assert saved["admins_earn_service_hours"] is value


async def _mine(w, as_user="admin"):
    data = await flows.call(w, "GET", "/me/service-hours", as_user=as_user)
    own = [b["name"].split()[0] for b in data["badges"] if w["marker"] in b["name"]]
    return data, own


async def _signed_in_earns(w, as_user="admin"):
    """What the menu uses, before any hours are loaded."""
    data = await flows.call(w, "GET", "/auth/me", as_user=as_user)
    return data["earns_service_hours"]


async def _totals(w):
    """The same people through the directory, a filter and the report."""
    db, admin = w["db"], w["users"]["admin"]
    db.expire_all()
    report = await activity_summary(
        db,
        ReportFilters(event_type_id=w["event_type"]),
        ReportScope(user_id=admin, role="ADMIN"),
    )
    return (
        (await directory_hours(db, [admin]))[admin],
        await db.scalar(select(verified_participation_hours()).where(User.id == admin)),
        report["volunteer_service_hours"],
    )


async def test_administrators_earn_only_while_the_setting_is_on(service):
    w = service
    db, admin = w["db"], w["users"]["admin"]

    # Off is the default. Hours from before the role was given still count.
    assert (await flows.call(w, "GET", "/events/settings"))[
        "admins_earn_service_hours"
    ] is False
    data, badges = await _mine(w)
    assert data["can_earn"] is False
    assert await _signed_in_earns(w) is False
    assert await _signed_in_earns(w, "volunteer") is True
    assert [Decimal(data[k]) for k in ("verified_hours", "coordinator_hours")] == [5, 0]
    assert Decimal(data["combined_hours"]) == 5
    assert [row["event_id"] for row in data["entries"]] == [str(w["before"][0])]
    assert badges == [] and data["journey"] == data["milestones"] == []
    await award_service_hour_badges(db, admin)
    assert not await db.scalar(
        select(func.count()).where(VolunteerAward.volunteer_user_id == admin)
    )
    # The volunteer at the administrator's event is unaffected.
    volunteer, _ = await _mine(w, "volunteer")
    assert volunteer["can_earn"] is True and Decimal(volunteer["verified_hours"]) == 4
    assert await _totals(w) == ((Decimal(5), Decimal(0)), Decimal(5), 9)
    detail = await flows.call(w, "GET", f"/events/{w['created'][0]}")
    assert detail["creator_earns_hours"] is False
    assert detail["creator_credit_eligible"] is False

    # On restores everything, including badges, without touching a record.
    await _set(w, True)
    assert await _signed_in_earns(w) is True
    data, badges = await _mine(w)
    assert data["can_earn"] is True
    assert [Decimal(data[k]) for k in ("verified_hours", "coordinator_hours")] == [8, 4]
    assert Decimal(data["combined_hours"]) == 12
    assert sorted(badges) == ["Five", "Ten"]
    assert await _totals(w) == ((Decimal(8), Decimal(4)), Decimal(8), 12)
    detail = await flows.call(w, "GET", f"/events/{w['created'][0]}")
    assert detail["creator_credit_eligible"] is True

    # Off again hides the badge that needed administrator hours, not the award.
    await _set(w, False)
    assert await _signed_in_earns(w) is False
    data, badges = await _mine(w)
    assert Decimal(data["combined_hours"]) == 5
    assert Decimal(data["coordinator_hours"]) == 0
    awards = select(func.count()).where(VolunteerAward.volunteer_user_id == admin)
    assert await db.scalar(awards) >= 2
    assert "Ten" not in badges


async def test_older_clients_leave_the_setting_unchanged(service):
    w = service
    await _set(w, True)
    current = await flows.call(w, "GET", "/events/settings")
    saved = await flows.call(
        w,
        "PUT",
        "/events/settings",
        {
            "auto_finalize_enabled": True,
            "auto_finalize_after_days": 20,
            "version": current["version"],
        },
    )
    assert saved["admins_earn_service_hours"] is True


async def test_event_teams_see_when_credit_is_not_counted(service):
    w = service

    async def counted(pair):
        event_id, registration_id = pair
        data = await flows.call(
            w, "GET", f"/events/{event_id}/participants/{registration_id}/service-hours"
        )
        # Attendance credit stays on record for certificates.
        assert data["status"] == "VERIFIED"
        return data["counts_toward_total"]

    assert await counted(w["before"]) is True
    assert await counted(w["during"]) is False
    assert await counted(w["created"]) is True


async def test_reassigning_the_same_role_keeps_its_date(service):
    db, admin = service["db"], service["users"]["admin"]
    role = await db.scalar(select(Role).where(Role.code == "ADMIN"))
    since = select(UserRole.assigned_at).where(UserRole.user_id == admin)
    before = await db.scalar(since)
    await assign_account_role(db, admin, role)
    await db.flush()
    assert await db.scalar(since) == before

    # A different role starts now, and its holder earns normally again.
    user_role = await db.scalar(select(Role).where(Role.code == "USER"))
    await assign_account_role(db, admin, user_role)
    await db.flush()
    assert await db.scalar(since) > before
    assert (await directory_hours(db, [admin]))[admin][0] == Decimal(8)
