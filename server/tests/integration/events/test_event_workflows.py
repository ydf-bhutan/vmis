"""Combined event workflows against migrated PostgreSQL and private storage fakes."""

import base64
import io
import json
import uuid
import zipfile
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio
from PIL import Image
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.modules.badge_rules.models import RecognitionLevel, RecognitionRule
from app.modules.coordinators.models.area_assignment import (
    AdministrativeAreaCoordinatorAssignment,
)
from app.modules.coordinators.models.organization_assignment import (
    OrganizationCoordinatorAssignment,
)
from app.modules.event_types.models import EventType
from app.modules.events.models import (
    Event,
    EventCertificateTemplateAsset,
    EventFeedback,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.files.models import FileUploadSession
from app.modules.locations.models import Location
from app.modules.public_coordinators.models import PublicCoordinatorProfile
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.seeders.seed_bhutan_locations import seed as seed_geography
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def events(files_api, monkeypatch):
    await seed_geography(files_api[1])
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = workflow["db"]
        event_type = EventType(
            name=f"Community activity {uuid.uuid4()}", is_active=True
        )
        db.add(event_type)
        await db.commit()
        workflow["event_type"] = str(event_type.id)
        yield workflow


async def published_event(w, *, as_user="admin", audience=None):
    now = datetime.now(ZoneInfo("Asia/Thimphu"))
    draft = await flows.call(
        w,
        "POST",
        "/events",
        {
            "title": "Community learning session",
            "event_type_id": w["event_type"],
            "description": "<p>Learn and contribute together.</p>",
            "start_at": (now + timedelta(days=1)).replace(hour=12).isoformat(),
            "end_at": (now + timedelta(days=1)).replace(hour=14).isoformat(),
            "registration_closes_at": (now + timedelta(hours=12)).isoformat(),
            "participation_format": "VIRTUAL",
            "meeting_platform": "GOOGLE_MEET",
            "meeting_link": "https://meet.google.com/abc-defg-hij",
            "capacity": 25,
            "service_hours": 2,
            "timezone_name": "Asia/Thimphu",
            **(audience or {}),
        },
        expected=201,
        as_user=as_user,
    )
    return await flows.call(
        w, "POST", f"/events/{draft['id']}/publish", as_user=as_user
    )


async def test_coordinator_contributions_review_and_overlap(events):
    from app.modules.service_hours.models import ServiceHourRecord

    w = events
    db = w["db"]
    published = await published_event(w)
    event = await db.get(Event, uuid.UUID(published["id"]))
    contributor = await db.get(User, w["users"]["volunteer"])
    second = await db.get(User, w["users"]["applicant"])
    second_id = second.id
    outsider = w["users"]["other_applicant"]
    role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    area_role = await db.scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    await assign_account_role(db, contributor.id, area_role)
    for user_id in (second.id, outsider):
        await assign_account_role(db, user_id, role)
    db.add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=contributor.id,
            administrative_area_id=uuid.UUID(w["area"]),
            started_at=datetime.now(UTC) - timedelta(days=2),
            assigned_by_user_id=w["users"]["admin"],
            source="ADMIN_MANUAL",
        )
    )
    event.created_by_user_id = contributor.id
    await db.commit()

    event_path = f"/events/{event.id}/coordinator-contributions"
    own_path = f"/me/service-hours/contributions/{event.id}"
    review_path = f"{event_path}/{contributor.id}"
    await flows.call(w, "GET", event_path, as_user="other_applicant", expected=404)
    await flows.call(
        w,
        "POST",
        event_path,
        {"email": second.email},
        as_user="other_applicant",
        expected=404,
    )
    await flows.call(
        w, "POST", event_path, {"email": second.email}, as_user="volunteer"
    )
    assignment = await flows.call(
        w, "POST", event_path, {"email": contributor.email}, as_user="volunteer"
    )
    assert (
        await flows.call(
            w, "POST", event_path, {"email": contributor.email}, as_user="volunteer"
        )
        == assignment
    )
    assert len((await flows.call(w, "GET", event_path))["items"]) == 2

    start = datetime.now(UTC).replace(microsecond=0) - timedelta(days=1)
    interval = {
        "start": start.isoformat(),
        "end": (start + timedelta(hours=2)).isoformat(),
    }
    submission = {
        "version": 1,
        "description": "Prepared and facilitated the session",
        "intervals": [interval],
    }
    await flows.call(w, "PUT", own_path, submission, as_user="volunteer", expected=409)

    event.start_at = start + timedelta(hours=1)
    event.end_at = start + timedelta(hours=3)
    event.registration_closes_at = start
    attendee = EventRegistration(
        event_id=event.id, volunteer_user_id=contributor.id, attendance_status="PRESENT"
    )
    db.add(attendee)
    await db.flush()
    db.add(
        ServiceHourRecord(
            registration_id=attendee.id,
            event_id=event.id,
            volunteer_user_id=contributor.id,
            hours=2,
            source="EVENT_CREDIT",
            status="VERIFIED",
            reviewed_at=event.end_at,
            reviewed_by_user_id=w["users"]["admin"],
        )
    )
    level = RecognitionLevel(code="OVERLAP_TEST", name="Overlap test award")
    db.add(level)
    await db.flush()
    db.add(
        RecognitionRule(
            recognition_level_id=level.id,
            eligible_user_type="VOLUNTEER",
            measurement_type="VERIFIED_VOLUNTEER_HOURS",
            award_method="AUTOMATIC",
            threshold_value=3,
            effective_at=start,
        )
    )
    await db.commit()

    await flows.call(
        w, "PUT", own_path, submission, as_user="other_applicant", expected=404
    )
    await flows.call(
        w,
        "PUT",
        own_path,
        {**submission, "intervals": [interval, interval]},
        as_user="volunteer",
        expected=422,
    )
    waiting = await flows.call(w, "PUT", own_path, submission, as_user="volunteer")
    pending_experience = await flows.call(
        w,
        "GET",
        f"/admin/volunteers/{w['users']['volunteer']}/event-experience?kind=coordinated",
    )
    assert pending_experience[0]["contribution_status"] == "PENDING"
    assert pending_experience[0]["verified_hours"] is None
    assert (
        await flows.call(w, "PUT", own_path, submission, as_user="volunteer") == waiting
    )
    verify = {"version": waiting["version"], "decision": "VERIFIED"}
    await flows.call(w, "PATCH", review_path, verify, as_user="volunteer", expected=403)
    await flows.call(
        w, "PATCH", review_path, verify, as_user="other_applicant", expected=404
    )
    await flows.call(
        w, "PATCH", review_path, {**verify, "decision": "REJECTED"}, expected=422
    )

    before = await flows.call(w, "GET", "/me/service-hours", as_user="volunteer")
    assert float(before["verified_hours"]) == 2
    assert float(before["coordinator_hours"]) == 0
    changes = await flows.call(
        w,
        "PATCH",
        review_path,
        {
            "version": waiting["version"],
            "decision": "CHANGES_REQUESTED",
            "feedback": "Separate preparation time clearly.",
        },
    )
    own = (
        await flows.call(
            w, "GET", "/me/service-hours/contributions", as_user="volunteer"
        )
    )["items"]
    assert len(own) == 1 and own[0]["feedback"] == "Separate preparation time clearly."
    await flows.call(w, "PATCH", review_path, verify, expected=409)
    revised = await flows.call(
        w,
        "PUT",
        own_path,
        {
            **submission,
            "version": changes["version"],
            "description": "One hour of preparation and one hour of facilitation.",
        },
        as_user="volunteer",
    )
    verify["version"] = revised["version"]
    decision = await flows.call(w, "PATCH", review_path, verify)
    assert await flows.call(w, "PATCH", review_path, verify) == decision
    result = (
        await flows.call(
            w, "GET", "/me/service-hours/contributions", as_user="volunteer"
        )
    )["items"][0]
    assert [record["status"] for record in result["history"]] == [
        "ASSIGNED",
        "PENDING",
        "CHANGES_REQUESTED",
        "PENDING",
        "VERIFIED",
    ]
    assert result["history"][-1]["actor_user_id"] == str(w["users"]["admin"])
    after = await flows.call(w, "GET", "/me/service-hours", as_user="volunteer")
    assert float(after["verified_hours"]) == 2
    assert float(after["coordinator_hours"]) == 2
    assert float(after["combined_hours"]) == 3
    assert after["badges"] == before["badges"]
    experience_path = f"/admin/volunteers/{w['users']['volunteer']}/event-experience"
    participated = await flows.call(w, "GET", experience_path + "?kind=participated")
    assert len(participated) == 1
    assert participated[0]["attendance_status"] == "PRESENT"
    assert float(participated[0]["verified_hours"]) == 2
    coordinated = await flows.call(w, "GET", experience_path + "?kind=coordinated")
    assert len(coordinated) == 1 and coordinated[0]["contribution_status"] == "VERIFIED"
    assert float(coordinated[0]["verified_hours"]) == 2
    assert not await flows.call(w, "GET", experience_path + "?search=no-such-event")
    await flows.call(w, "GET", experience_path, as_user="other_volunteer", expected=403)
    await flows.call(
        w,
        "GET",
        f"/admin/volunteers/{w['users']['other_volunteer']}/event-experience",
        as_user="volunteer",
        expected=404,
    )
    await flows.call(
        w,
        "GET",
        f"/admin/coordinators/{w['users']['other_volunteer']}/event-experience",
        expected=404,
    )
    staff_history = await flows.call(
        w,
        "GET",
        f"/admin/coordinators/{w['users']['volunteer']}/event-experience?kind=coordinated",
    )
    assert staff_history[0]["event_id"] == published["id"]
    from app.modules.onboarding.services.common import WorkflowActor
    from app.modules.portfolios.event_experience import list_experience
    from app.shared import PaginationParams

    scoped_actor = WorkflowActor(
        w["users"]["volunteer"], frozenset({"hours.read"}), frozenset(), True
    )
    unrelated_actor = WorkflowActor(
        second_id, frozenset({"hours.read"}), frozenset(), True
    )
    visible, meta = await list_experience(
        db,
        scoped_actor,
        w["users"]["volunteer"],
        "participated",
        PaginationParams(page_size=1),
        None,
    )
    assert len(visible) == 1 and meta.total_items == 1
    hidden, _ = await list_experience(
        db,
        unrelated_actor,
        w["users"]["volunteer"],
        "participated",
        PaginationParams(),
        None,
    )
    assert hidden == []
    escaped, _ = await list_experience(
        db,
        scoped_actor,
        w["users"]["volunteer"],
        "participated",
        PaginationParams(),
        "%",
    )
    assert escaped == []
    created_only = await published_event(w)
    created_record = await db.get(Event, uuid.UUID(created_only["id"]))
    created_record.created_by_user_id = w["users"]["volunteer"]
    await db.commit()
    creator_history = await flows.call(w, "GET", experience_path + "?kind=coordinated")
    created_entry = next(
        item for item in creator_history if item["event_id"] == created_only["id"]
    )
    assert created_entry["event_creator"] is True
    assert created_entry["contribution_status"] is None
    assert created_entry["verified_hours"] is None
    paged = await w["client"].get(
        "/api/v1" + experience_path + "?kind=coordinated&page_size=1&page=2",
        headers=w["headers"]["admin"],
    )
    assert paged.status_code == 200 and paged.json()["meta"]["total_items"] == 2
    assert len(paged.json()["data"]) == 1
    assert any(
        item["name"] == "Overlap test award" and float(item["remaining_hours"]) == 1
        for item in after["milestones"]
    )

    second_submission = await flows.call(
        w, "PUT", own_path, submission, as_user="applicant"
    )
    await flows.call(
        w,
        "PATCH",
        f"{event_path}/{second_id}",
        {
            "version": second_submission["version"],
            "decision": "REJECTED",
            "feedback": "The submitted time could not be confirmed.",
        },
        as_user="volunteer",
    )
    own_second = (
        await flows.call(
            w, "GET", "/me/service-hours/contributions", as_user="applicant"
        )
    )["items"]
    assert own_second[0]["status"] == "REJECTED"
    portfolio = await flows.call(w, "GET", "/me/portfolio", as_user="volunteer")
    assert portfolio["has_coordinator_contributions"] is True
    staff_portfolio = await flows.call(
        w, "GET", f"/admin/coordinators/{w['users']['volunteer']}/portfolio"
    )
    totals = staff_portfolio["volunteer_hours"]
    assert (
        float(totals["verified"]),
        float(totals["coordinator"]),
        float(totals["combined"]),
    ) == (2, 2, 3)


async def test_daily_attendance_hours_cannot_be_replaced_by_event_override(events):
    w = events
    published = await published_event(w)
    db = w["db"]
    event = await db.get(Event, uuid.UUID(published["id"]))
    db.add(
        EventSession(
            event_id=event.id,
            session_order=0,
            session_date=event.start_at.date(),
            start_at=event.start_at,
            end_at=event.end_at,
            service_hours=event.service_hours,
        )
    )
    await db.commit()
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/service-hours",
        {"service_hours": 1},
        expected=409,
    )


async def test_event_audience_and_onboarding_gate(events):
    w = events
    db = w["db"]
    organization = await flows.organization(w)
    role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    creator = w["users"]["other_applicant"]
    profile = await db.get(UserProfile, w["users"]["volunteer"])
    profile.nationality_country_id = None
    profile.cid_status = None
    await assign_account_role(db, creator, role)
    db.add(
        OrganizationCoordinatorAssignment(
            user_id=creator,
            organization_id=uuid.UUID(organization["id"]),
            started_at=datetime.now(UTC),
            assigned_by_user_id=w["users"]["admin"],
            source="ADMIN_MANUAL",
        )
    )
    await db.commit()

    policy = await flows.call(
        w, "GET", "/events/submission-policy", as_user="other_applicant"
    )
    assert [item["id"] for item in policy["organizations"]] == [organization["id"]]
    scoped = await published_event(
        w,
        as_user="other_applicant",
        audience={
            "visibility_scope": "RESTRICTED",
            "dzongkhag_ids": [w["area"]],
            "audience_user_ids": [str(w["users"]["applicant"])],
        },
    )
    assert scoped["status"] == "OPEN"
    assert scoped["visibility_scope"] == "RESTRICTED"
    assert [item["id"] for item in scoped["audience_organizations"]] == [
        organization["id"]
    ]
    assert scoped["audience_dzongkhags"] == []
    assert scoped["audience_users"] == []
    another = await flows.organization(w, "Second assignment")
    db.add(
        OrganizationCoordinatorAssignment(
            user_id=creator,
            organization_id=uuid.UUID(another["id"]),
            started_at=datetime.now(UTC),
            assigned_by_user_id=w["users"]["admin"],
            source="ADMIN_MANUAL",
        )
    )
    await db.commit()
    selected = await published_event(
        w,
        as_user="other_applicant",
        audience={
            "visibility_scope": "RESTRICTED",
            "organization_ids": [another["id"], str(uuid.uuid4())],
        },
    )
    assert [item["id"] for item in selected["audience_organizations"]] == [
        another["id"]
    ]
    public = await published_event(w)
    private = await published_event(
        w,
        audience={
            "visibility_scope": "RESTRICTED",
            "audience_user_ids": [
                str(w["users"]["applicant"]),
                str(w["users"]["volunteer"]),
            ],
        },
    )
    rows = await flows.call(w, "GET", "/events/opportunities", as_user="applicant")
    ids = {row["id"] for row in rows}
    assert {public["id"], private["id"]} <= ids
    assert scoped["id"] not in ids
    details = await flows.call(
        w, "GET", f"/events/{private['id']}/volunteer-view", as_user="applicant"
    )
    assert details["audience_users"] == []
    await flows.call(
        w,
        "GET",
        f"/events/{private['id']}/volunteer-view",
        as_user="other_volunteer",
        expected=404,
    )
    await flows.call(
        w,
        "POST",
        f"/events/{private['id']}/registrations",
        as_user="volunteer",
        expected=403,
    )

    area_id = uuid.UUID(w["area"])
    country_id = (await db.get(Location, area_id)).country_id
    district_role = await db.scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    district_creator = w["users"]["applicant"]
    await assign_account_role(db, district_creator, district_role)
    db.add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=district_creator,
            administrative_area_id=area_id,
            started_at=datetime.now(UTC),
            assigned_by_user_id=w["users"]["admin"],
            source="ADMIN_MANUAL",
        )
    )
    profile.country_id = country_id
    profile.location_id = area_id
    profile.nationality_country_id = country_id
    profile.cid_status = "NO_CID"
    await db.commit()

    district = await published_event(w, as_user="applicant")
    assert [item["id"] for item in district["audience_dzongkhags"]] == [w["area"]]
    rows = await flows.call(w, "GET", "/events/opportunities", as_user="volunteer")
    assert district["id"] in {row["id"] for row in rows}
    assert scoped["id"] not in {row["id"] for row in rows}

    await flows.member(w, organization["id"])
    rows = await flows.call(
        w, "GET", "/events/opportunities?audience=ORGANIZATION", as_user="volunteer"
    )
    assert scoped["id"] in {row["id"] for row in rows}
    assert selected["id"] not in {row["id"] for row in rows}
    await flows.call(
        w,
        "POST",
        f"/events/{scoped['id']}/registrations",
        as_user="volunteer",
        expected=403,
    )
    consent = await flows.consent(w, organization["id"])
    await flows.call(w, "POST", f"/admin/volunteer-consents/{consent['id']}/verify", {})
    await flows.call(
        w,
        "POST",
        f"/events/{scoped['id']}/registrations",
        as_user="volunteer",
        expected=201,
    )
    await flows.call(
        w,
        "POST",
        f"/events/{scoped['id']}/registrations",
        as_user="other_volunteer",
        expected=404,
    )


async def test_public_coordinator_publication_requires_live_appointment(events):
    w = events
    db = w["db"]
    owner = "other_applicant"
    user_id = w["users"][owner]
    role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    role_id = role.id
    org = await flows.organization(w, "Public coordinator school")
    assignment = OrganizationCoordinatorAssignment(
        user_id=user_id,
        organization_id=uuid.UUID(org["id"]),
        started_at=datetime.now(UTC),
        assigned_by_user_id=w["users"]["admin"],
        source="ADMIN_MANUAL",
    )
    await assign_account_role(db, user_id, role)
    db.add(assignment)
    await db.commit()

    image = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, format="PNG")
    upload = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "portrait.png",
            "content_type": "image/png",
            "size_bytes": len(image.getvalue()),
            "purpose": "COORDINATOR_PUBLIC_PORTRAIT",
        },
        as_user=owner,
        expected=201,
    )
    upload_session_id = upload["upload_session_id"]
    session = await db.get(FileUploadSession, uuid.UUID(upload_session_id))
    w["storage"].put(
        "vmis-private",
        session.upload_object_key,
        image.getvalue(),
        "image/png",
        {"file-id": upload["file_id"]},
    )
    await flows.call(
        w, "POST", f"/files/uploads/{upload_session_id}/complete", as_user=owner
    )
    own_path = "/me/public-coordinator-profile"
    admin_path = f"/admin/public-coordinators/{user_id}"
    public_path = "/public/coordinators?dzongkhag=Thimphu"
    eligible = await flows.call(w, "GET", "/admin/public-coordinators")
    assert (
        next(row for row in eligible if row["id"] == str(user_id))["visibility"]
        == "NOT_PUBLISHED"
    )
    await flows.call(w, "GET", admin_path, as_user="applicant", expected=403)
    profile = await flows.call(
        w,
        "PUT",
        own_path,
        {
            "version": 0,
            "introduction": "I support volunteer projects.",
            "portrait_file_id": upload["file_id"],
        },
        as_user=owner,
    )
    submitted = await flows.call(
        w, "POST", f"{own_path}/submit", {"version": profile["version"]}, as_user=owner
    )
    assert await flows.call(w, "GET", public_path, as_user="anonymous") == []
    published = await flows.call(
        w,
        "POST",
        f"{admin_path}/review",
        {"version": submitted["version"], "action": "publish"},
    )
    rows = await flows.call(w, "GET", public_path, as_user="anonymous")
    assert len(rows) == 1
    assert rows[0]["assignments"][0]["organization"] == org["name"]
    assert set(rows[0]) == {
        "id",
        "name",
        "assignments",
        "portrait_url",
        "introduction",
        "quote",
    }
    assert rows[0]["id"] != str(user_id)
    assert (
        await flows.call(
            w,
            "GET",
            "/public/coordinators?search=workflow-other_applicant",
            as_user="anonymous",
        )
        == []
    )
    options = await flows.call(
        w, "GET", "/public/coordinators/options", as_user="anonymous"
    )
    assert org["name"] in options["organizations"]
    portrait = f"/public/coordinators/{rows[0]['id']}/portrait"
    assert (await flows.call(w, "GET", portrait, as_user="anonymous"))["download_url"]

    draft = await flows.call(
        w,
        "PUT",
        own_path,
        {
            "version": published["version"],
            "introduction": "I organize community activities.",
            "portrait_file_id": upload["file_id"],
        },
        as_user=owner,
    )
    pending = await flows.call(
        w, "POST", f"{own_path}/submit", {"version": draft["version"]}, as_user=owner
    )
    await flows.call(
        w,
        "POST",
        f"{admin_path}/review",
        {"version": pending["version"], "action": "request-changes"},
        expected=422,
    )
    returned = await flows.call(
        w,
        "POST",
        f"{admin_path}/review",
        {
            "version": pending["version"],
            "action": "request-changes",
            "feedback": "Please name an activity.",
        },
    )
    assert returned["draft"]["feedback"] == "Please name an activity."
    assert (await flows.call(w, "GET", public_path, as_user="anonymous"))[0][
        "introduction"
    ] == rows[0]["introduction"]
    pending = await flows.call(
        w, "POST", f"{own_path}/submit", {"version": returned["version"]}, as_user=owner
    )
    rejected = await flows.call(
        w,
        "POST",
        f"{admin_path}/review",
        {
            "version": pending["version"],
            "action": "reject",
            "feedback": "Please revise the introduction.",
        },
    )
    assert rejected["draft"]["status"] == "REJECTED"
    assert rejected["visibility"] == "PUBLISHED"
    pending = await flows.call(
        w, "POST", f"{own_path}/submit", {"version": rejected["version"]}, as_user=owner
    )
    hidden = await flows.call(
        w, "POST", f"{own_path}/hide", {"version": pending["version"]}, as_user=owner
    )
    assert hidden["visibility"] == "NOT_PUBLISHED"
    assert await flows.call(w, "GET", public_path, as_user="anonymous") == []
    await flows.call(w, "GET", portrait, as_user="anonymous", expected=404)
    for version in (pending["version"], hidden["version"]):
        await flows.call(
            w,
            "POST",
            f"{admin_path}/review",
            {"version": version, "action": "publish"},
            expected=409,
        )
    pending = await flows.call(
        w, "POST", f"{own_path}/submit", {"version": hidden["version"]}, as_user=owner
    )
    republished = await flows.call(
        w,
        "POST",
        f"{admin_path}/review",
        {"version": pending["version"], "action": "publish"},
    )
    assert republished["history"][0]["action"] == "PUBLISH"
    assert (await flows.call(w, "GET", public_path, as_user="anonymous"))[0][
        "introduction"
    ] == "I organize community activities."
    await flows.call(
        w,
        "GET",
        portrait + f"?revision={published['draft']['number']}",
        as_user="anonymous",
        expected=404,
    )

    with pytest.raises(IntegrityError, match="fk_public_coordinator_published"):
        async with db.begin_nested():
            db.add(
                PublicCoordinatorProfile(
                    user_id=w["users"]["applicant"],
                    published_revision_id=uuid.UUID(submitted["draft"]["id"]),
                )
            )
            await db.flush()

    second_org = await flows.organization(w, "Public coordinator second school")
    db.add(
        OrganizationCoordinatorAssignment(
            user_id=user_id,
            organization_id=uuid.UUID(second_org["id"]),
            started_at=datetime.now(UTC),
            assigned_by_user_id=w["users"]["admin"],
            source="ADMIN_MANUAL",
        )
    )
    await db.commit()
    active = await flows.call(w, "GET", public_path, as_user="anonymous")
    assert len(active) == 1
    assert {item["organization"] for item in active[0]["assignments"]} == {
        org["name"],
        second_org["name"],
    }
    await db.execute(
        update(OrganizationCoordinatorAssignment)
        .where(OrganizationCoordinatorAssignment.id == assignment.id)
        .values(is_active=False, ended_at=datetime.now(UTC))
    )
    await db.commit()
    active = await flows.call(w, "GET", public_path, as_user="anonymous")
    assert [item["organization"] for item in active[0]["assignments"]] == [
        second_org["name"]
    ]
    await db.execute(
        update(User).where(User.id == user_id).values(status=UserStatus.DEACTIVATED)
    )
    await db.commit()
    assert await flows.call(w, "GET", public_path, as_user="anonymous") == []
    await db.execute(
        update(User).where(User.id == user_id).values(status=UserStatus.ACTIVE)
    )
    await db.commit()
    await db.execute(
        update(OrganizationCoordinatorAssignment)
        .where(OrganizationCoordinatorAssignment.user_id == user_id)
        .values(is_active=False, ended_at=datetime.now(UTC))
    )
    await db.commit()
    assert await flows.call(w, "GET", public_path, as_user="anonymous") == []
    await flows.call(w, "GET", portrait, as_user="anonymous", expected=404)
    assert (
        await db.scalar(select(UserRole.role_id).where(UserRole.user_id == user_id))
        == role_id
    )


async def test_publish_calendar_and_private_management(events):
    w = events
    event = await published_event(w)
    assert event["status"] == "OPEN"
    assert event["timezone_name"] == "Asia/Thimphu"
    await flows.call(
        w,
        "GET",
        f"/events/{event['id']}/participants",
        as_user="volunteer",
        expected=403,
    )
    now = datetime.now(UTC)
    await flows.call(
        w,
        "GET",
        "/events/calendar?"
        + urlencode(
            {
                "range_start": (now - timedelta(days=1)).isoformat(),
                "range_end": (now + timedelta(days=3)).isoformat(),
            }
        ),
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event['id']}/report",
        {"event_summary": "Not finished", "results_challenges": "Not finished"},
        expected=409,
    )


async def test_session_attendance_rejects_registration_for_another_event(events):
    first = await published_event(events)
    second = await published_event(events)
    db = events["db"]
    start = datetime.now(UTC)
    session = EventSession(
        event_id=uuid.UUID(first["id"]),
        session_order=0,
        session_date=start.date(),
        start_at=start,
        end_at=start + timedelta(hours=1),
        service_hours=1,
    )
    registration = EventRegistration(
        event_id=uuid.UUID(second["id"]), volunteer_user_id=events["users"]["volunteer"]
    )
    db.add_all([session, registration])
    await db.flush()
    with pytest.raises(
        IntegrityError, match="fk_session_attendance_registration_event"
    ):
        async with db.begin_nested():
            db.add(
                EventSessionAttendance(
                    event_id=session.event_id,
                    event_session_id=session.id,
                    registration_id=registration.id,
                )
            )
            await db.flush()


async def test_shortlist_owner_scope_and_membership(events):
    w = events
    root = "/volunteer-shortlists"
    row = await flows.call(w, "POST", root, {"name": "Community event"}, expected=201)
    path = f"{root}/{row['id']}"
    volunteer_id = str(w["users"]["volunteer"])
    payload = {"version": row["version"], "volunteer_ids": [volunteer_id, volunteer_id]}
    added = await flows.call(w, "POST", f"{path}/volunteers/add", payload)
    assert added["volunteer_count"] == 1
    await flows.call(w, "POST", f"{path}/volunteers/add", payload, expected=409)
    await flows.call(w, "GET", path, as_user="volunteer", expected=403)
    listed = await flows.call(w, "GET", root)
    assert any(
        item["id"] == row["id"] and item["volunteer_count"] == 1 for item in listed
    )


async def test_coordinator_shortlist_requires_live_appointment_and_merges_hours(events):
    from app.modules.service_hours.models import CoordinatorServiceContribution

    w = events
    db = w["db"]
    coordinator_id = w["users"]["applicant"]
    role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    await assign_account_role(db, coordinator_id, role)
    organization = await flows.organization(w)
    start = datetime.now(UTC) - timedelta(days=1)
    assignment = OrganizationCoordinatorAssignment(
        user_id=coordinator_id,
        organization_id=uuid.UUID(organization["id"]),
        started_at=start,
        assigned_by_user_id=w["users"]["admin"],
        source="ADMIN_MANUAL",
    )
    db.add(assignment)
    await db.commit()
    for offset in (0, 1):
        event = await published_event(w)
        db.add(
            CoordinatorServiceContribution(
                event_id=uuid.UUID(event["id"]),
                user_id=coordinator_id,
                status="VERIFIED",
                intervals=[
                    {
                        "start": (start + timedelta(hours=offset)).isoformat(),
                        "end": (start + timedelta(hours=offset + 2)).isoformat(),
                    }
                ],
            )
        )
    await db.commit()
    root = "/volunteer-shortlists"
    shortlist = await flows.call(
        w,
        "POST",
        f"{root}?kind=coordinator",
        {"name": "Coordinator shortlist"},
        expected=201,
    )
    path = f"{root}/{shortlist['id']}"
    await flows.call(w, "GET", path, expected=404)
    await flows.call(
        w, "GET", f"{path}?kind=coordinator", as_user="volunteer", expected=403
    )
    rows = await flows.call(
        w,
        "GET",
        f"{path}/volunteers?kind=coordinator&assignment_type=ORGANIZATION&min_hours=3&max_hours=3",
    )
    assert [row["user_id"] for row in rows] == [str(coordinator_id)]
    assert float(rows[0]["verified_coordinator_hours"]) == 3
    payload = {"version": shortlist["version"], "volunteer_ids": [str(coordinator_id)]}
    added = await flows.call(
        w, "POST", f"{path}/volunteers/add?kind=coordinator", payload
    )
    assert added["volunteer_count"] == 1
    assignment.is_active = False
    assignment.ended_at = datetime.now(UTC)
    await db.commit()
    assert (await flows.call(w, "GET", f"{path}?kind=coordinator"))[
        "volunteer_count"
    ] == 0
    await flows.call(
        w,
        "POST",
        f"{path}/volunteers/add?kind=coordinator",
        {**payload, "version": added["version"]},
        expected=403,
    )


async def test_shortlist_filters_use_approved_skills_and_verified_hours(events):
    from app.modules.portfolio_records.models import (
        PortfolioRecord,
        PortfolioReviewPolicy,
    )
    from app.modules.service_hours.models import ServiceHourRecord
    from app.modules.skills.models import Skill

    w = events
    db = w["db"]
    skill = Skill(name=f"First aid {uuid.uuid4()}")
    db.add(skill)
    if not await db.get(PortfolioReviewPolicy, "SKILL"):
        db.add(PortfolioReviewPolicy(kind="SKILL"))
    await db.flush()
    for user, record_status in [
        ("volunteer", "APPROVED"),
        ("other_volunteer", "PENDING"),
    ]:
        document = await flows.ready_document(w, user, purpose="PORTFOLIO_EVIDENCE")
        db.add(
            PortfolioRecord(
                user_id=w["users"][user],
                request_id=uuid.uuid4(),
                kind="SKILL",
                skill_id=skill.id,
                title="First aid",
                document_file_id=uuid.UUID(document),
                status=record_status,
            )
        )
    published = await published_event(w)
    event_id = uuid.UUID(published["id"])
    for user, hour_status, hours in [
        ("volunteer", "VERIFIED", 5),
        ("other_volunteer", "PENDING", 20),
    ]:
        registration = EventRegistration(
            event_id=event_id, volunteer_user_id=w["users"][user]
        )
        db.add(registration)
        await db.flush()
        db.add(
            ServiceHourRecord(
                registration_id=registration.id,
                event_id=event_id,
                volunteer_user_id=w["users"][user],
                hours=hours,
                source="MANUAL",
                status=hour_status,
                reviewed_at=datetime.now(UTC) if hour_status == "VERIFIED" else None,
            )
        )
    await db.commit()
    shortlist = await flows.call(
        w, "POST", "/volunteer-shortlists", {"name": "Filtered"}, expected=201
    )
    path = f"/volunteer-shortlists/{shortlist['id']}/volunteers"
    rows = await flows.call(
        w, "GET", f"{path}?skill_id={skill.id}&min_hours=4&max_hours=6&page_size=1"
    )
    assert [row["user_id"] for row in rows] == [str(w["users"]["volunteer"])]
    assert float(rows[0]["verified_participation_hours"]) == 5
    assert not await flows.call(w, "GET", f"{path}?skill_id={skill.id}&min_hours=6")
    zero = await flows.call(w, "GET", f"{path}?max_hours=0")
    assert str(w["users"]["other_volunteer"]) in [row["user_id"] for row in zero]
    await flows.call(w, "GET", f"{path}?min_hours=6&max_hours=5", expected=422)
    await flows.call(w, "GET", f"{path}?min_hours=-1", expected=422)
    volunteer = await db.get(User, w["users"]["volunteer"])
    volunteer.status = UserStatus.SUSPENDED
    await db.commit()
    assert not await flows.call(w, "GET", f"{path}?skill_id={skill.id}")


async def test_cluster_dzongkhag_admin_report_handoff(events):
    w = events
    db = w["db"]
    cluster_id = w["users"]["other_volunteer"]
    dzongkhag_id = w["users"]["other_applicant"]
    cluster_role = await db.scalar(
        select(Role).where(Role.code == "CLUSTER_COORDINATOR")
    )
    dzongkhag_role = await db.scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    await assign_account_role(db, cluster_id, cluster_role)
    await assign_account_role(db, dzongkhag_id, dzongkhag_role)
    db.add_all(
        [
            OrganizationCoordinatorAssignment(
                user_id=cluster_id,
                organization_id=uuid.UUID((await flows.organization(w))["id"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=w["users"]["admin"],
                source="ADMIN_MANUAL",
            ),
            AdministrativeAreaCoordinatorAssignment(
                user_id=dzongkhag_id,
                administrative_area_id=uuid.UUID(w["area"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=w["users"]["admin"],
                source="ADMIN_MANUAL",
            ),
        ]
    )
    await db.commit()
    published = await published_event(w, as_user="other_volunteer")
    event = await db.get(Event, uuid.UUID(published["id"]))
    now = datetime.now(UTC)
    event.start_at = (now - timedelta(days=1)).replace(hour=12)
    event.end_at = event.start_at + timedelta(hours=1)
    event.registration_closes_at = event.start_at - timedelta(days=1)
    event.completed_at = now
    event.status = "COMPLETED"
    db.add(
        EventRegistration(event_id=event.id, volunteer_user_id=w["users"]["volunteer"])
    )
    await db.commit()
    school_rows = await flows.call(
        w,
        "GET",
        "/admin/reports/schools?search=Workflow+Organization",
    )
    assert any(row["primary"] == "Workflow Organization" for row in school_rows)
    period_filter = event.start_at.date().isoformat()
    school_overview = await flows.call(
        w,
        "GET",
        f"/admin/reports/overview?date_from={period_filter}&date_to={period_filter}",
    )
    assert any(
        row["label"] == "Workflow Organization" and row["value"] == 0
        for row in school_overview["school_attendance_rates"]
    )
    school_docx = await w["client"].get(
        "/api/v1/admin/reports/export/schools.docx?search=Workflow+Organization",
        headers=w["headers"]["admin"],
    )
    assert school_docx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(school_docx.content)) as document:
        assert b"Workflow Organization" in document.read("word/document.xml")
    draft = await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Draft for review.",
            "results_challenges": "Draft outcome notes.",
            "workflow_action": "SAVE_DRAFT",
        },
        as_user="other_volunteer",
    )
    assert draft["status"] == "DRAFT"
    deleted_draft = await w["client"].delete(
        f"/api/v1/events/{event.id}/report",
        headers=w["headers"]["other_volunteer"],
    )
    assert deleted_draft.status_code == 204
    report = await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "Participants completed the activity.",
        },
        as_user="other_volunteer",
    )
    assert report["status"] == "SUBMITTED"
    assert report["workflow_stage"] == "DZONGKHAG_REVIEW"
    transition_path = f"/admin/reports/{report['id']}/transition"
    returned = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "RETURN", "comment": "Add the outcome evidence."},
        as_user="other_applicant",
    )
    assert returned["status"] == "RETURNED"
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "Participants completed the activity with verified attendance.",
        },
        as_user="other_volunteer",
    )
    await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "FORWARD"},
        as_user="other_applicant",
    )
    returned_again = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "RETURN", "comment": "Clarify the final outcome."},
    )
    assert returned_again["status"] == "RETURNED"
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "The final outcome was documented and checked.",
        },
        as_user="other_volunteer",
    )
    approved = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "APPROVE"},
    )
    assert approved["status"] == "APPROVED"

    period = event.start_at.date().isoformat()
    preview = await flows.call(
        w,
        "GET",
        f"/admin/reports/consolidated/preview?dzongkhag_id={w['area']}&date_from={period}&date_to={period}",
        as_user="other_applicant",
    )
    assert preview["stats"]["source_reports"] == 1
    consolidated = await flows.call(
        w,
        "POST",
        "/admin/reports/consolidated",
        {
            "dzongkhag_id": w["area"],
            "title": "Thimphu monthly report",
            "date_from": period,
            "date_to": period,
            "activities": "Schools completed the activity.",
            "achievements": "The outcomes were documented.",
            "challenges": "No unresolved challenges recorded.",
            "recommendations": "Continue tracking participation.",
            "remarks": "Based on accepted Cluster report submissions.",
            "workflow_action": "SUBMIT",
        },
        as_user="other_applicant",
    )
    assert consolidated["status"] == "SUBMITTED"
    reviewed = await flows.call(
        w,
        "POST",
        f"/admin/reports/consolidated/{consolidated['id']}/transition",
        {"action": "RETURN", "comment": "Add an improvement action."},
    )
    assert reviewed["status"] == "RETURNED"
    corrected = await flows.call(
        w,
        "PUT",
        f"/admin/reports/consolidated/{consolidated['id']}",
        {
            "dzongkhag_id": w["area"],
            "title": "Thimphu monthly report",
            "date_from": period,
            "date_to": period,
            "activities": "Schools completed the activity.",
            "achievements": "The outcomes were documented.",
            "challenges": "No unresolved challenges recorded.",
            "recommendations": "Track attendance and provide follow-up support.",
            "remarks": "Corrected after Administrator feedback.",
            "workflow_action": "SUBMIT",
        },
        as_user="other_applicant",
    )
    assert corrected["status"] == "SUBMITTED"
    accepted = await flows.call(
        w,
        "POST",
        f"/admin/reports/consolidated/{consolidated['id']}/transition",
        {"action": "APPROVE"},
    )
    assert accepted["status"] == "APPROVED"


async def test_event_feedback_analytics_pages_and_exports(events):
    published = await published_event(events)
    event_id = uuid.UUID(published["id"])
    db = events["db"]
    event = await db.get(Event, event_id)
    rating_id, answer_id = uuid.uuid4(), uuid.uuid4()
    event.feedback_questions = [
        {
            "id": str(rating_id),
            "prompt": "Workshop rating",
            "response_type": "RATING",
            "rating_max": 10,
        },
        {
            "id": str(answer_id),
            "prompt": "=Describe the workshop",
            "response_type": "LONG_TEXT",
        },
    ]
    now = datetime.now(UTC)
    for user, rating, answer, submitted_at in [
        ("volunteer", 10, "Share more examples", now),
        ("other_volunteer", 7, "=Share an agenda", now - timedelta(days=1)),
    ]:
        db.add(
            EventRegistration(
                event_id=event_id,
                volunteer_user_id=events["users"][user],
                attendance_status="PRESENT",
            )
        )
        await db.flush()
        db.add(
            EventFeedback(
                event_id=event_id,
                volunteer_user_id=events["users"][user],
                submitted_at=submitted_at,
                custom_answers={str(rating_id): rating, str(answer_id): answer},
            )
        )
    await db.commit()

    path = f"/events/{event_id}/feedback"
    answers = f"{path}/answers?question_id={answer_id}&sort_by=oldest"
    await flows.call(events, "GET", answers, as_user="volunteer", expected=403)
    page = await events["client"].get(
        f"/api/v1{answers}&page_size=1&page=2", headers=events["headers"]["admin"]
    )
    assert page.status_code == 200, page.text
    assert page.headers["cache-control"] == "no-store"
    result = page.json()
    assert result["meta"]["total_items"] == 2
    assert result["data"][0]["answer"] == "Share more examples"
    assert set(result["data"][0]) == {"id", "answer", "submitted_at"}
    filtered = await flows.call(events, "GET", f"{answers}&search=AGENDA")
    assert [row["answer"] for row in filtered] == ["=Share an agenda"]
    ratings = await flows.call(events, "GET", f"{path}?rating=10")
    assert [row["custom_answers"][str(rating_id)] for row in ratings] == [10]
    await flows.call(
        events, "GET", f"{path}/answers?question_id={rating_id}", expected=422
    )

    export_url = f"/api/v1{path}/export"
    headers = events["headers"]["admin"]
    workbook = await events["client"].get(
        export_url,
        params={
            "format": "xlsx",
            "view": "question",
            "question_id": str(answer_id),
            "search": "agenda",
        },
        headers=headers,
    )
    assert workbook.status_code == 200, workbook.text
    assert workbook.headers["content-disposition"].endswith(".xlsx")
    with zipfile.ZipFile(io.BytesIO(workbook.content)) as document:
        data = document.read("xl/worksheets/sheet1.xml")
        assert b"=Share an agenda" in data
        assert b"Share more examples" not in data
        assert b"<f>" not in data
    summary = await events["client"].get(
        export_url, params={"view": "summary", "search": "rating"}, headers=headers
    )
    assert summary.status_code == 200
    assert (
        "Workshop rating" in summary.text
        and "Describe the workshop" not in summary.text
    )
    default_export = await events["client"].get(export_url, headers=headers)
    assert "Additional comment" in default_export.text
    assert "=Describe the workshop" in default_export.text


async def test_attendance_feedback_report_and_certificate(events, monkeypatch):
    w = events
    published = await published_event(w)
    db = w["db"]
    event = await db.get(Event, uuid.UUID(published["id"]))
    now = datetime.now(UTC)
    event.start_at = now - timedelta(hours=1)
    event.end_at = now + timedelta(hours=1)
    event.registration_closes_at = now - timedelta(hours=2)
    registration = EventRegistration(
        event_id=event.id, volunteer_user_id=w["users"]["volunteer"]
    )
    db.add(registration)
    await db.commit()
    for action in ["CHECK_IN", "CHECK_OUT"]:
        scanned = await flows.call(
            w,
            "POST",
            "/events/attendance/scan",
            {
                "qr_payload": json.dumps(
                    {
                        "type": "VMIS_EVENT_ATTENDANCE",
                        "version": 1,
                        "event_id": str(event.id),
                        "action": action,
                    }
                )
            },
            as_user="volunteer",
        )
        assert scanned["attendance_status"] == "PRESENT"
    event.end_at = datetime.now(UTC) - timedelta(seconds=1)
    await db.commit()
    from app.modules.service_hours.models import ServiceHourRecord

    hours_record = await db.scalar(
        select(ServiceHourRecord).where(
            ServiceHourRecord.registration_id == registration.id
        )
    )
    assert hours_record.status == "VERIFIED" and hours_record.hours == 2
    progress = await flows.call(w, "GET", "/me/service-hours", as_user="volunteer")
    assert float(progress["verified_hours"]) == 2
    with pytest.raises(IntegrityError, match="fk_service_hour_registration_identity"):
        async with db.begin_nested():
            await db.execute(
                update(ServiceHourRecord)
                .where(ServiceHourRecord.id == hours_record.id)
                .values(volunteer_user_id=w["users"]["other_volunteer"])
            )
    event.feedback_questions = [
        {
            "id": f"00000000-0000-4000-8000-00000000000{i}",
            "prompt": prompt,
            "response_type": "RATING",
            "required": True,
            "options": [],
            "rating_max": 5,
        }
        for i, prompt in enumerate(
            ["Overall", "Organization", "Relevance", "Safety"], 1
        )
    ]
    await db.commit()
    feedback = {
        "overall_rating": 4,
        "organization_rating": 4,
        "relevance_rating": 5,
        "safety_rating": 5,
        "content": "Helpful session",
    }
    await flows.call(
        w, "PUT", f"/events/{event.id}/feedback/me", feedback, as_user="volunteer"
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/feedback/me",
        feedback,
        as_user="volunteer",
        expected=409,
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/feedback/me",
        feedback,
        as_user="other_volunteer",
        expected=403,
    )
    summary = await flows.call(w, "GET", f"/events/{event.id}/feedback/summary")
    assert (
        summary["total_responses"] == 1
        and summary["ratings"]["00000000-0000-4000-8000-000000000001"]["average"] == 4
    )
    await flows.call(
        w,
        "PUT",
        f"/events/{event.id}/report",
        {
            "event_summary": "<p>Participants learned together.</p>",
            "results_challenges": "<p>The activity met its objectives.</p>",
            "funds_received": "100.00",
            "expenditure": "75.00",
        },
    )
    reports = await flows.call(w, "GET", "/events/reports")
    assert any(row["event_id"] == str(event.id) for row in reports)
    exported = await w["client"].get(
        f"/api/v1/events/{event.id}/report/export", headers=w["headers"]["admin"]
    )
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as document:
        assert b"Participants learned together" in document.read("word/document.xml")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from pydantic import SecretStr

    w["settings"].certificate_signing_private_key_pem = SecretStr(
        Ed25519PrivateKey.generate()
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )
    from app.modules.events.services import certificate_issuance, certificate_signing

    monkeypatch.setattr(certificate_issuance, "get_settings", lambda: w["settings"])
    monkeypatch.setattr(certificate_signing, "get_settings", lambda: w["settings"])
    await flows.call(w, "POST", f"/events/{event.id}/certificates/issue")
    certificate = await flows.call(
        w, "GET", f"/events/{event.id}/certificate/me", as_user="volunteer"
    )
    assert certificate["event_id"] == str(event.id) and certificate[
        "certificate_number"
    ].startswith("VOL-")
    await db.refresh(event)
    assert event.certificate_template_version_id is not None
    from app.modules.events.models import EventCertificate

    issued = await db.scalar(
        select(EventCertificate).where(
            EventCertificate.registration_id == registration.id
        )
    )
    skills = await flows.call(
        w,
        "GET",
        f"/admin/reports/skills?date_from={now.date().isoformat()}&date_to={now.date().isoformat()}",
    )
    assert any(row["id"] == str(issued.id) for row in skills)
    overview = await flows.call(
        w,
        "GET",
        f"/admin/reports/overview?date_from={now.date().isoformat()}&date_to={now.date().isoformat()}",
    )
    assert "verified_achievements" in overview
    assert "verified_achievement_trends" in overview
    assert "school_attendance_rates" in overview
    report = await flows.call(
        w,
        "POST",
        "/admin/reports/system",
        {
            "title": "Integration system report",
            "period": "monthly",
            "date_from": now.date().isoformat(),
            "date_to": now.date().isoformat(),
            "conclusions": "The event generated one issued certificate.",
        },
        expected=200,
    )
    docx = await w["client"].get(
        f"/api/v1/admin/reports/system/{report['id']}/export.docx",
        headers=w["headers"]["admin"],
    )
    assert docx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(docx.content)) as document:
        assert b"Integration system report" in document.read("word/document.xml")
    updated = await flows.call(
        w,
        "PUT",
        f"/admin/reports/system/{report['id']}",
        {
            "title": "Updated system report",
            "period": "monthly",
            "date_from": now.date().isoformat(),
            "date_to": now.date().isoformat(),
            "conclusions": "Analysis updated using the source records.",
        },
    )
    assert updated["title"] == "Updated system report"
    removed = await w["client"].delete(
        f"/api/v1/admin/reports/system/{report['id']}",
        headers=w["headers"]["admin"],
    )
    assert removed.status_code == 204
    with pytest.raises(IntegrityError, match="fk_certificate_registration_identity"):
        async with db.begin_nested():
            await db.execute(
                update(EventCertificate)
                .where(EventCertificate.id == issued.id)
                .values(volunteer_user_id=w["users"]["other_volunteer"])
            )
    verification = await w["client"].get(
        f"/api/v1/events/certificates/{issued.id}/verify"
    )
    assert verification.status_code == 200
    assert verification.json()["data"]["status"] == "VALID"
    assert "cid_hash" not in verification.json()["data"]
    identity = await w["client"].post(
        f"/api/v1/events/certificates/{issued.id}/verify-cid",
        json={"cid": "12345678901"},
    )
    assert identity.status_code == 401
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{issued.id}/revoke",
        {"reason": "Correcting the issued certificate"},
        as_user="volunteer",
        expected=403,
    )
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{issued.id}/revoke",
        {"reason": "Correcting the issued certificate"},
    )
    verification = await w["client"].get(
        f"/api/v1/events/certificates/{issued.id}/verify"
    )
    assert verification.json()["data"]["status"] == "REVOKED"


async def test_certificate_image_references_are_retained_and_authorized(events):
    w = events
    image = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, format="PNG")
    content = image.getvalue()
    upload = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "certificate-mark.png",
            "content_type": "image/png",
            "size_bytes": len(content),
            "purpose": "GENERAL_PRIVATE_IMAGE",
        },
        expected=201,
    )
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(upload["upload_session_id"])
    )
    w["storage"].put(
        "vmis-private",
        session.upload_object_key,
        content,
        "image/png",
        {"file-id": upload["file_id"]},
    )
    await flows.call(
        w, "POST", f"/files/uploads/{upload['upload_session_id']}/complete"
    )
    template = await flows.call(
        w,
        "POST",
        "/events/certificate-templates",
        {
            "template_name": "Community template",
            "brand_label": "VMIS",
            "certificate_title": "Participation",
            "intro_text": "This certifies that",
            "participation_text": "participated in",
            "accent_color": "#C2410C",
            "orientation": "LANDSCAPE",
            "text_color": "#29231F",
            "font_family": "SERIF",
            "signature_blocks": [
                {
                    "name": "Coordinator",
                    "title": "Programme coordinator",
                    "image_data": "data:image/png;base64,"
                    + base64.b64encode(content).decode("ascii"),
                }
            ],
            "layout_json": {
                "orientation": "LANDSCAPE",
                "elements": [
                    {
                        "id": "mark",
                        "type": "image",
                        "file_id": upload["file_id"],
                        "x": 0.1,
                        "y": 0.1,
                        "width": 0.2,
                        "height": 0.2,
                    }
                ],
            },
        },
        expected=201,
    )
    asset = await w["db"].get(
        EventCertificateTemplateAsset,
        (uuid.UUID(template["id"]), uuid.UUID(upload["file_id"])),
    )
    assert asset is not None
    path = f"/api/v1/events/certificate-templates/{template['id']}/assets/{upload['file_id']}"
    response = await w["client"].get(path, headers=w["headers"]["admin"])
    assert response.status_code == 200 and response.content == content
    denied = await w["client"].get(path, headers=w["headers"]["volunteer"])
    assert denied.status_code == 403
