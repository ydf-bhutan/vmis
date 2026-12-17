"""Staff take part in events without a volunteer application, against PostgreSQL."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from sqlalchemy import select

from app.core.config import get_settings
from app.main import app
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventRegistration
from app.modules.users.models import UserProfile
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


def _provide(settings):
    return lambda: settings


@pytest_asyncio.fixture
async def staff(files_api, monkeypatch):
    async for w in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = w["db"]
        event_type = EventType(name=f"Participation {uuid.uuid4()}", is_active=True)
        db.add(event_type)
        # Adults with complete profiles; consent is not the subject here.
        for label in ("admin", "applicant"):
            profile = await db.get(UserProfile, w["users"][label])
            profile.nationality_country_id = uuid.UUID(w["country"])
            profile.cid_status = "NO_CID"
            profile.date_of_birth = profile.date_of_birth.replace(year=1990)
        await db.commit()
        settings = w["settings"].model_copy(
            update={"onboarding_consent_policy": "NONE"}
        )
        w["settings"] = settings
        app.dependency_overrides[get_settings] = _provide(settings)
        w["event_type"] = event_type.id
        yield w


async def _event(w, *, creator="other_volunteer"):
    start = datetime.now(UTC) + timedelta(days=3)
    event = Event(
        title="Riverbank clean-up",
        event_type_id=w["event_type"],
        created_by_user_id=w["users"][creator],
        status="OPEN",
        published_at=datetime.now(UTC),
        start_at=start,
        end_at=start + timedelta(hours=3),
        registration_closes_at=start - timedelta(hours=2),
    )
    w["db"].add(event)
    await w["db"].commit()
    return event


async def _register(w, event, as_user, expected=201):
    return await flows.call(
        w,
        "POST",
        f"/events/{event.id}/registrations",
        {},
        as_user=as_user,
        expected=expected,
    )


async def _basis(w, event, as_user):
    return await w["db"].scalar(
        select(EventRegistration.participation_basis).where(
            EventRegistration.event_id == event.id,
            EventRegistration.volunteer_user_id == w["users"][as_user],
        )
    )


async def test_administrators_take_part_as_staff_but_not_in_their_own_events(staff):
    w = staff
    event = await _event(w)
    # No volunteer application and no Organization / Institution membership,
    # although independent volunteers are switched off in this workflow.
    status = await flows.call(w, "GET", "/me/onboarding-status")
    assert status["volunteer"]["volunteer_role"] is False
    assert status["volunteer"]["participation_basis"] == "STAFF"
    assert status["volunteer"]["eligible_for_participation"] is True
    await _register(w, event, "admin")
    assert await _basis(w, event, "admin") == "STAFF"

    participants = await flows.call(w, "GET", f"/events/{event.id}/participants")
    assert [row["participation_basis"] for row in participants] == ["STAFF"]

    own = await _event(w, creator="admin")
    detail = await flows.call(w, "GET", f"/events/{own.id}/volunteer-view")
    assert detail["current_user_on_event_team"] is True
    refused = await _register(w, own, "admin", expected=409)
    assert "help run this event" in refused["detail"]

    # A volunteer's place is still recorded as volunteering. The membership
    # rule still applies to volunteers, so allow independent volunteers here.
    settings = w["settings"].model_copy(
        update={"onboarding_allow_independent_volunteers": True}
    )
    app.dependency_overrides[get_settings] = _provide(settings)
    await _register(w, event, "volunteer")
    assert await _basis(w, event, "volunteer") == "VOLUNTEER"


async def test_coordinators_take_part_once_their_psea_certificate_is_cleared(staff):
    w = staff
    event = await _event(w)
    await _register(w, event, "applicant", expected=403)

    row = await flows.application(w, area=True)
    await flows.call(
        w, "POST", f"/admin/coordinator-applications/{row['id']}/approve", {}
    )
    # Appointed but not yet cleared: still a basic account for participation.
    await _register(w, event, "applicant", expected=403)

    submitted = await flows.call(
        w,
        "PUT",
        f"/me/coordinator-applications/{row['id']}/psea-certificate",
        {
            "psea_certificate_file_id": await flows.ready_document(
                w, "applicant", "COORDINATOR_DOCUMENT"
            )
        },
        as_user="applicant",
    )
    await flows.call(
        w,
        "POST",
        f"/admin/coordinator-applications/{row['id']}/psea-certificate/approve",
        {"version": submitted["psea_version"]},
    )
    await _register(w, event, "applicant")
    assert await _basis(w, event, "applicant") == "STAFF"

    # A participant cannot also join the event team, and a team member
    # cannot register as a participant.
    path = f"/events/{event.id}/coordinator-contributions"
    email = {"email": "applicant@workflow.example.com"}
    await flows.call(w, "POST", path, email, expected=409)
    other = await _event(w, creator="admin")
    await flows.call(w, "POST", f"/events/{other.id}/coordinator-contributions", email)
    await _register(w, other, "applicant", expected=409)


async def test_basic_accounts_still_need_volunteer_approval(staff):
    w = staff
    event = await _event(w)
    await _register(w, event, "other_applicant", expected=403)
    status = await flows.call(w, "GET", "/me/onboarding-status", as_user="applicant")
    assert status["volunteer"]["participation_basis"] is None
    assert "VOLUNTEER_ROLE_NOT_ASSIGNED" in status["volunteer"]["blocking_reasons"]
