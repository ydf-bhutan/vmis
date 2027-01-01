"""Combined event workflows against migrated PostgreSQL and private storage fakes."""

import base64
import hashlib
import io
import uuid
import zipfile
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio
from PIL import Image
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import IntegrityError

from app.modules.audit.models import AuditOutbox
from app.modules.audit.services.ingestion import drain_batch
from app.modules.badge_rules.models import RecognitionLevel, RecognitionRule
from app.modules.coordinators.models.area_assignment import (
    AdministrativeAreaCoordinatorAssignment,
)
from app.modules.coordinators.models.organization_assignment import (
    OrganizationCoordinatorAssignment,
)
from app.modules.emails.models import EmailJob
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.event_types.models import EventType
from app.modules.events.models import (
    Event,
    EventCertificateTemplateAsset,
    EventCertificateTemplateVersion,
    EventFeedback,
    EventRegistration,
    EventReport,
    EventSession,
    EventSessionAttendance,
)
from app.modules.files.models import FileUploadSession
from app.modules.locations.models import Location
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.onboarding.models import WorkflowEvent
from app.modules.public_coordinators.models import PublicCoordinatorProfile
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.seeders.seed_bhutan_locations import seed as seed_geography
from tests.support import onboarding as flows
from tests.support.email import config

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
    # One person cannot coordinate overlapping events, so give each its own day.
    created = w.setdefault("published_by", {})
    day = now + timedelta(days=1 + created.get(as_user, 0))
    created[as_user] = created.get(as_user, 0) + 1
    draft = await flows.call(
        w,
        "POST",
        "/events",
        {
            "title": "Community learning session",
            "event_type_id": w["event_type"],
            "description": "<p>Learn and contribute together.</p>",
            "start_at": day.replace(hour=12).isoformat(),
            "end_at": day.replace(hour=14).isoformat(),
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


async def test_public_events_expose_only_upcoming_national_summaries(events):
    w = events
    now = datetime.now(UTC)
    published = await published_event(w)
    for overrides in (
        {"visibility_scope": "RESTRICTED"},
        {"status": "DRAFT", "published_at": None},
        {"status": "CANCELLED", "cancelled_at": now},
        {"status": "ARCHIVED", "archived_at": now},
        {"registration_closes_at": now - timedelta(hours=1)},
        {"start_at": now - timedelta(minutes=30)},
    ):
        values = {
            "title": "Event excluded from the landing page",
            "event_type_id": uuid.UUID(w["event_type"]),
            "created_by_user_id": w["users"]["admin"],
            "status": "OPEN",
            "published_at": now - timedelta(hours=1),
            "start_at": now + timedelta(hours=2),
            "end_at": now + timedelta(hours=3),
            "registration_closes_at": now + timedelta(hours=1),
        }
        w["db"].add(Event(**(values | overrides)))
    await w["db"].commit()

    response = await w["client"].get("/api/v1/public/events?page=1&page_size=3")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    payload = response.json()
    assert payload["meta"]["total_items"] == 1
    [entry] = payload["data"]
    assert entry["id"] == published["id"]
    assert entry["participation_format"] == "VIRTUAL"
    assert set(entry) == {
        "id",
        "title",
        "event_type_name",
        "start_at",
        "end_at",
        "timezone_name",
        "participation_format",
        "registration_closes_at",
        "banner_theme",
        "banner_url",
    }
    await flows.call(
        w,
        "POST",
        f"/events/{published['id']}/registrations",
        as_user="anonymous",
        expected=401,
    )


async def test_public_event_detail_excludes_private_content_and_restricted_events(
    events,
):
    w = events
    image = io.BytesIO()
    Image.new("RGB", (32, 18), "orange").save(image, format="PNG")
    content = image.getvalue()
    uploaded = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "event.png",
            "content_type": "image/png",
            "size_bytes": len(content),
            "purpose": "GENERAL_PRIVATE_IMAGE",
        },
        expected=201,
    )
    upload = await w["db"].get(
        FileUploadSession, uuid.UUID(uploaded["upload_session_id"])
    )
    w["storage"].put(
        "vmis-private",
        upload.upload_object_key,
        content,
        "image/png",
        {"file-id": uploaded["file_id"]},
    )
    await flows.call(
        w, "POST", f"/files/uploads/{uploaded['upload_session_id']}/complete"
    )
    event = await published_event(w, audience={"banner_file_id": uploaded["file_id"]})
    await w["db"].execute(
        update(Event)
        .where(Event.id == uuid.UUID(event["id"]))
        .values(venue_name="<p>Thimphu &amp; community venue</p>")
    )
    await w["db"].commit()
    path = f"/api/v1/public/events/{event['id']}"
    response = await w["client"].get(path)
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    data = response.json()["data"]
    assert data["description"] == "Learn and contribute together."
    assert data["venue_name"] == "Thimphu & community venue"
    assert data["registration_open"] is True
    assert data["banner_url"]
    assert not {"meeting_link", "attachments", "banner_file_id"}.intersection(data)
    await w["db"].execute(
        update(Event)
        .where(Event.id == uuid.UUID(event["id"]))
        .values(visibility_scope="RESTRICTED")
    )
    await w["db"].commit()
    assert (await w["client"].get(path)).status_code == 404


async def test_admin_can_grant_and_revoke_event_coordinator_access(events):
    w = events
    db = w["db"]
    event = await published_event(w)
    coordinator = await db.get(User, w["users"]["volunteer"])
    coordinator_role = await db.scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    await assign_account_role(db, coordinator.id, coordinator_role)
    db.add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=coordinator.id,
            administrative_area_id=uuid.UUID(w["area"]),
            started_at=datetime.now(UTC) - timedelta(days=1),
            assigned_by_user_id=w["users"]["admin"],
            source="ADMIN_MANUAL",
        )
    )
    await db.commit()
    path = f"/events/{event['id']}"
    grant = {"user_id": str(coordinator.id), "manages_event": True}
    await flows.call(w, "GET", path, as_user="volunteer", expected=404)
    await flows.call(
        w,
        "POST",
        f"{path}/coordinator-contributions",
        grant,
        as_user="volunteer",
        expected=404,
    )
    assignment = await flows.call(w, "POST", f"{path}/coordinator-contributions", grant)
    assert (await flows.call(w, "GET", path, as_user="volunteer"))["can_co_manage"]
    await flows.call(w, "GET", f"{path}/participants", as_user="volunteer")
    await flows.call(
        w,
        "POST",
        f"{path}/coordinator-contributions",
        {**grant, "manages_event": False},
    )
    await flows.call(w, "GET", path, as_user="volunteer", expected=404)
    await db.commit()
    await drain_batch(db)
    [revoked] = await flows.call(
        w,
        "GET",
        f"/admin/audit-logs?target_id={assignment['id']}&action=EVENT_MANAGEMENT_REVOKED",
    )
    assert revoked["changes"]["before"]["manages_event"] is True
    assert revoked["changes"]["after"]["manages_event"] is False
    assert revoked["target"]["scope"]["event_id"] == event["id"]


async def test_creator_credit_requires_completed_event_and_resolved_roster(events):
    from app.modules.service_hours.services.creator_credit import creator_credit_windows
    from app.modules.service_hours.services.directory import directory_hours

    db = events["db"]
    published = await published_event(events)
    event = await db.get(Event, uuid.UUID(published["id"]))
    creator = event.created_by_user_id
    event.end_at = datetime.now(UTC) - timedelta(hours=1)
    event.start_at = event.end_at - timedelta(hours=2)
    event.registration_closes_at = event.start_at
    event.service_hours = 2
    event.status = "COMPLETED"
    participant = EventRegistration(
        event_id=event.id,
        volunteer_user_id=events["users"]["volunteer"],
        attendance_status="PRESENT",
    )
    db.add(participant)

    async def check(expected):
        await db.flush()
        windows = await creator_credit_windows(db, creator, [event.id])
        assert bool(windows.get(event.id)) == bool(expected)
        assert (await directory_hours(db, [creator]))[creator][1] == expected

    await check(2)
    details = await flows.call(events, "GET", f"/events/{event.id}")
    assert details["creator_credit_eligible"] is True
    other = EventRegistration(
        event_id=event.id, volunteer_user_id=events["users"]["applicant"]
    )
    db.add(other)
    await check(0)
    other.attendance_status = "ABSENT"
    other.attendance_review_required = True
    await check(0)
    other.attendance_review_required = False
    await check(2)
    event.status = "ARCHIVED"
    await check(2)
    report = EventReport(
        event_id=event.id,
        submitted_by_user_id=creator,
        event_summary="Summary",
        results_challenges="Results",
        status="DRAFT",
    )
    db.add(report)
    await check(2)
    report.status = "SUBMITTED"
    await check(2)
    event.status = "COMPLETED"
    await check(2)
    event.status = "ARCHIVED"
    participant.attendance_review_required = True
    await check(0)
    participant.attendance_review_required = False
    participant.attendance_status = "ABSENT"
    await check(0)
    participant.attendance_status = "PRESENT"
    participant.status = "CANCELLED"
    await check(0)
    participant.status = "REGISTERED"
    report.status = "RETURNED"
    await check(2)
    report.status = "APPROVED"
    await check(2)
    other.status = "CANCELLED"
    day = EventSession(
        event_id=event.id,
        session_order=0,
        session_date=event.start_at.date(),
        start_at=event.start_at,
        end_at=event.end_at,
        service_hours=2,
    )
    db.add(day)
    await check(0)
    db.add(
        EventSessionAttendance(
            event_id=event.id,
            event_session_id=day.id,
            registration_id=participant.id,
            attendance_status="PRESENT",
        )
    )
    await check(2)


async def test_coordinator_finalizes_only_owned_events(events):
    w = events
    db = w["db"]
    role = await db.scalar(select(Role).where(Role.code == "DZONGKHAG_COORDINATOR"))
    owner = w["users"]["applicant"]
    await assign_account_role(db, owner, role)
    db.add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=owner,
            administrative_area_id=uuid.UUID(w["area"]),
            started_at=datetime.now(UTC),
            assigned_by_user_id=w["users"]["admin"],
            source="ADMIN_MANUAL",
        )
    )
    await db.commit()
    published = await published_event(w)
    event = await db.get(Event, uuid.UUID(published["id"]))
    event.end_at = datetime.now(UTC) - timedelta(hours=1)
    event.start_at = event.end_at - timedelta(hours=2)
    event.registration_closes_at = event.start_at
    await db.commit()
    path = f"/events/{event.id}/archive"
    await flows.call(w, "POST", path, as_user="applicant", expected=404)
    event.created_by_user_id = owner
    await db.commit()
    result = await flows.call(w, "POST", path, as_user="applicant")
    assert result["status"] == "ARCHIVED"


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
        {"user_id": str(second.id)},
        as_user="other_applicant",
        expected=404,
    )
    await flows.call(
        w, "POST", event_path, {"user_id": str(second.id)}, as_user="volunteer"
    )
    assignment = await flows.call(
        w, "POST", event_path, {"user_id": str(contributor.id)}, as_user="volunteer"
    )
    assert (
        await flows.call(
            w, "POST", event_path, {"user_id": str(contributor.id)}, as_user="volunteer"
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
    event.status = "ARCHIVED"
    db.add(
        EventReport(
            event_id=event.id,
            submitted_by_user_id=contributor.id,
            event_summary="Summary",
            results_challenges="Results",
            status="SUBMITTED",
        )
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
    assert float(pending_experience[0]["verified_hours"]) == 2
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
    assert float(before["coordinator_hours"]) == 2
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
    assert float(after["coordinator_hours"]) == 3
    assert float(after["combined_hours"]) == 3
    # The two initial hours overlap entirely. Verified preparation adds one hour.
    assert float(before["combined_hours"]) == 2
    assert not any(b["name"] == level.name for b in before["badges"])
    assert sum(b["name"] == level.name for b in after["badges"]) == 1
    experience_path = f"/admin/volunteers/{w['users']['volunteer']}/event-experience"
    participated = await flows.call(w, "GET", experience_path + "?kind=participated")
    assert len(participated) == 1
    assert participated[0]["attendance_status"] == "PRESENT"
    assert float(participated[0]["verified_hours"]) == 2
    coordinated = await flows.call(w, "GET", experience_path + "?kind=coordinated")
    assert len(coordinated) == 1 and coordinated[0]["contribution_status"] == "VERIFIED"
    assert float(coordinated[0]["verified_hours"]) == 3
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
    from app.modules.portfolios.services.event_experience import list_experience
    from app.shared import PaginationParams

    scoped_actor = WorkflowActor(
        w["users"]["volunteer"], frozenset({"hours.read_others"}), frozenset(), True
    )
    unrelated_actor = WorkflowActor(
        second_id, frozenset({"hours.read_others"}), frozenset(), True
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
        for item in before["milestones"]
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
    ) == (2, 3, 3)


async def test_contribution_audit_keeps_private_review_text_in_domain_history(events):
    db = events["db"]
    published = await published_event(events)
    event_id = published["id"]
    participant_id = events["users"]["volunteer"]
    participant = await db.get(User, participant_id)
    role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    await assign_account_role(db, participant_id, role)
    event = await db.get(Event, uuid.UUID(event_id))
    event.start_at = datetime.now(UTC) - timedelta(hours=4)
    event.end_at = event.start_at + timedelta(hours=2)
    event.registration_closes_at = event.start_at - timedelta(hours=1)
    start, end = event.start_at.isoformat(), event.end_at.isoformat()
    await db.commit()
    path = f"/events/{event_id}/coordinator-contributions"
    own = f"/me/service-hours/contributions/{event_id}"
    assignment = await flows.call(
        events, "POST", path, {"user_id": str(participant.id)}
    )
    submission = {
        "version": assignment["version"],
        "description": "Private contribution description",
        "intervals": [{"start": start, "end": end}],
    }
    submitted = await flows.call(events, "PUT", own, submission, as_user="volunteer")
    assert (
        await flows.call(events, "PUT", own, submission, as_user="volunteer")
        == submitted
    )
    review = f"{path}/{participant_id}"
    for decision in ("CHANGES_REQUESTED", "REJECTED"):
        reviewed = await flows.call(
            events,
            "PATCH",
            review,
            {
                "version": submitted["version"],
                "decision": decision,
                "feedback": "Private coordinator review",
            },
        )
        if decision == "CHANGES_REQUESTED":
            submission["version"] = reviewed["version"]
            submitted = await flows.call(
                events, "PUT", own, submission, as_user="volunteer"
            )
    await drain_batch(db)
    audit = await flows.call(
        events, "GET", f"/admin/audit-logs?target_id={assignment['id']}"
    )
    assert [row["action"] for row in reversed(audit)] == [
        "CONTRIBUTOR_ASSIGNED",
        "CONTRIBUTION_SUBMITTED",
        "CONTRIBUTION_CHANGES_REQUESTED",
        "CONTRIBUTION_RESUBMITTED",
        "CONTRIBUTION_REJECTED",
    ]
    rejected = audit[0]
    assert rejected["outcome"] == "succeeded"
    assert rejected["target"]["name"] == "Volunteer Test"
    assert rejected["target"]["scope"]["event_name"] == published["title"]
    assert rejected["changes"]["before"]["status"] == "PENDING"
    assert rejected["changes"]["after"]["hours"] == "2.00"
    assert "Private contribution description" not in str(audit)
    assert "Private coordinator review" not in str(audit)
    assert start not in str(audit)


@pytest.mark.parametrize("decision", ["VERIFIED", "REJECTED"])
async def test_participant_hours_review_stages_private_history_atomically(
    events, monkeypatch, decision
):
    from app.modules.service_hours.models import ServiceHourAction, ServiceHourRecord
    from app.modules.service_hours.services import badge_awards as badge_awards_service
    from app.modules.service_hours.services import (
        service_hours as service_hours_service,
    )

    db = events["db"]
    published = await published_event(events)
    event = await db.get(Event, uuid.UUID(published["id"]))
    event.start_at = datetime.now(UTC) - timedelta(hours=4)
    event.end_at = event.start_at + timedelta(hours=2)
    event.registration_closes_at = event.start_at - timedelta(hours=1)
    registration = EventRegistration(
        event_id=event.id,
        volunteer_user_id=events["users"]["volunteer"],
        attendance_status="PRESENT",
    )
    db.add(registration)
    await db.flush()
    record = ServiceHourRecord(
        event_id=event.id,
        volunteer_user_id=registration.volunteer_user_id,
        registration_id=registration.id,
        hours=1,
        status="PENDING",
        source="MANUAL",
    )
    db.add(record)
    await db.flush()
    event_id, registration_id, record_id = event.id, registration.id, record.id
    await db.commit()
    path = f"/events/{event_id}/participants/{registration_id}/service-hours"
    audit_path = f"/admin/audit-logs?target_id={record_id}"
    payload = {"decision": decision, "note": "Private assessment note"}
    await flows.call(events, "PATCH", path, payload, as_user="volunteer", expected=403)

    original = service_hours_service.capture

    async def fail_after_staging(db, **fields):
        await original(db, **fields)
        await db.flush()
        raise RuntimeError("injected audit staging failure")

    with monkeypatch.context() as patch:
        for module in (service_hours_service, badge_awards_service):
            patch.setattr(module, "capture", fail_after_staging)
        with pytest.raises(RuntimeError, match="injected audit staging failure"):
            await flows.call(events, "PATCH", path, payload)
    assert (await db.get(ServiceHourRecord, record_id)).status == "PENDING"
    assert not await db.scalar(
        select(AuditOutbox.id).where(
            AuditOutbox.payload["entity_id"].astext == str(record_id)
        )
    )
    assert not await db.scalar(
        select(ServiceHourAction.id).where(
            ServiceHourAction.service_hour_record_id == record_id
        )
    )
    await flows.call(events, "PATCH", path, payload)
    await flows.call(events, "PATCH", path, payload, expected=409)
    assert await flows.call(events, "GET", audit_path) == []
    action = await db.scalar(
        select(ServiceHourAction).where(
            ServiceHourAction.service_hour_record_id == record_id
        )
    )
    assert action.note == payload["note"]
    event = await db.get(Event, event_id)
    event.title = "Renamed after review"
    await db.commit()
    await drain_batch(db)
    [entry] = await flows.call(events, "GET", audit_path)
    assert entry["action"] == f"PARTICIPANT_HOURS_{decision}"
    assert entry["outcome"] == "succeeded"
    assert entry["target"]["name"] == "Volunteer Test"
    assert entry["target"]["scope"]["event_name"] == published["title"]
    assert entry["changes"]["before"]["status"] == "PENDING"
    assert entry["changes"]["after"]["status"] == decision
    assert payload["note"] not in str(entry)


async def test_event_credit_adjustment_and_attendance_share_one_credit_audit(events):
    from app.modules.service_hours.models import ServiceHourRecord

    db = events["db"]
    published = await published_event(events)
    event = await db.get(Event, uuid.UUID(published["id"]))
    event.start_at = datetime.now(UTC) - timedelta(hours=4)
    event.end_at = event.start_at + timedelta(hours=2)
    event.registration_closes_at = event.start_at - timedelta(hours=1)
    registration = EventRegistration(
        event_id=event.id, volunteer_user_id=events["users"]["volunteer"]
    )
    db.add(registration)
    await db.commit()
    path = f"/events/{event.id}"
    attendance = f"{path}/participants/{registration.id}/attendance"
    await flows.call(events, "PUT", f"{path}/service-hours", {"service_hours": "1.25"})
    await flows.call(events, "PUT", f"{path}/service-hours", {"service_hours": "1.25"})
    await flows.call(events, "PATCH", attendance, {"action": "PRESENT"})
    await flows.call(events, "PATCH", attendance, {"action": "PRESENT"})
    await flows.call(events, "PATCH", attendance, {"action": "ABSENT"})
    await flows.call(events, "PATCH", attendance, {"action": "ABSENT"})
    record = await db.scalar(
        select(ServiceHourRecord).where(
            ServiceHourRecord.registration_id == registration.id
        )
    )
    await db.commit()
    await drain_batch(db)
    entries = await flows.call(
        events, "GET", f"/admin/audit-logs?target_id={record.id}"
    )
    assert [row["action"] for row in reversed(entries)] == [
        "PARTICIPANT_HOURS_VERIFIED",
        "PARTICIPANT_HOURS_REVOKED",
    ]
    interventions = await flows.call(
        events,
        "GET",
        f"/admin/audit-logs?target_id={registration.id}&action=ATTENDANCE_UPDATED",
    )
    assert [row["changes"]["to"] for row in reversed(interventions)] == [
        "PRESENT",
        "ABSENT",
    ]
    assert [row["correlation_id"] for row in interventions] == [
        row["correlation_id"] for row in entries
    ]
    assert entries[0]["changes"]["before"]["verified_hours"] == "1.25"
    assert entries[0]["changes"]["after"]["verified_hours"] == "0.00"
    [adjustment] = await flows.call(
        events, "GET", "/admin/audit-logs?action=EVENT_SERVICE_HOURS_UPDATED"
    )
    assert adjustment["changes"]["before"]["service_hours"] == "2.00"
    assert adjustment["changes"]["after"]["service_hours"] == "1.25"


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
    assert district["status"] == "PENDING_APPROVAL"
    await flows.call(
        w, "POST", f"/events/{district['id']}/review", {"decision": "APPROVE"}
    )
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


async def test_waitlist_promotes_after_confirmed_volunteer_withdraws(events):
    w = events
    db = w["db"]
    w["settings"].onboarding_consent_policy = "NONE"
    w["settings"].onboarding_allow_independent_volunteers = True
    profile = await db.get(UserProfile, w["users"]["other_volunteer"])
    profile.nationality_country_id = uuid.UUID(w["country"])
    profile.cid_status = "NO_CID"
    await db.commit()

    event = await published_event(w, audience={"capacity": 1})
    path = f"/events/{event['id']}"
    confirmed = await flows.call(
        w, "POST", f"{path}/registrations", as_user="volunteer", expected=201
    )
    assert confirmed["status"] == "REGISTERED"
    await flows.call(
        w, "POST", f"{path}/registrations", as_user="other_volunteer", expected=409
    )
    queued = await flows.call(
        w,
        "POST",
        f"{path}/registrations/waitlist",
        as_user="other_volunteer",
        expected=201,
    )
    assert queued["status"] == "WAITLISTED"
    image = io.BytesIO()
    Image.new("RGB", (24, 24), "orange").save(image, format="PNG")
    avatar = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "avatar.png",
            "content_type": "image/png",
            "size_bytes": len(image.getvalue()),
            "purpose": "USER_AVATAR",
        },
        as_user="volunteer",
        expected=201,
    )
    upload = await db.get(FileUploadSession, uuid.UUID(avatar["upload_session_id"]))
    w["storage"].put(
        "vmis-private",
        upload.upload_object_key,
        image.getvalue(),
        "image/png",
        {"file-id": avatar["file_id"]},
    )
    await flows.call(
        w,
        "POST",
        f"/files/uploads/{avatar['upload_session_id']}/complete",
        as_user="volunteer",
    )
    await flows.call(
        w,
        "PATCH",
        "/me/avatar",
        {"file_id": avatar["file_id"]},
        as_user="volunteer",
    )
    roster_view = await flows.call(w, "GET", f"{path}/volunteer-view")
    assert len(roster_view["participant_avatar_urls"]) == 1
    detail = await flows.call(
        w, "GET", f"{path}/volunteer-view", as_user="other_volunteer"
    )
    assert detail["current_user_waitlist_position"] == 1
    assert detail["registered_count"] == 1
    assert detail["participant_avatar_urls"] == []
    await flows.call(
        w,
        "DELETE",
        f"{path}/registrations/me",
        {"reason": "Unable to attend"},
        as_user="volunteer",
    )
    detail = await flows.call(
        w, "GET", f"{path}/volunteer-view", as_user="other_volunteer"
    )
    assert detail["current_user_registration_status"] == "REGISTERED"
    assert detail["current_user_waitlist_position"] is None
    history = list(
        await db.scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_type"].astext == "event_registration",
                AuditOutbox.payload["changes"]["event_id"].astext == event["id"],
            )
        )
    )
    assert sorted(item["action"] for item in history) == [
        "EVENT_REGISTERED",
        "EVENT_WAITLISTED",
        "REGISTRATION_CANCELLED",
        "WAITLIST_PROMOTED",
    ]
    # Only the confirmed place is worth an email.
    told = await db.execute(
        select(NotificationMessage.type, NotificationReceipt.email_job_id)
        .join(NotificationReceipt)
        .where(NotificationReceipt.user_id == w["users"]["other_volunteer"])
    )
    assert {kind: job is not None for kind, job in told} == {
        "EVENT_WAITLISTED": False,
        "EVENT_WAITLIST_PROMOTED": True,
    }
    promoted = next(item for item in history if item["action"] == "WAITLIST_PROMOTED")
    assert promoted["actor_type"] == "system"
    assert promoted["entity_id"] == queued["id"]
    assert "Unable to attend" not in str(history)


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


async def test_event_unpublish_republish_and_delete_preserve_registration_history(
    events,
):
    event = await published_event(events)
    path = f"/events/{event['id']}"
    draft = await flows.call(events, "POST", f"{path}/unpublish")
    assert draft["status"] == "DRAFT"
    assert draft["published_at"] is None
    published = await flows.call(events, "POST", f"{path}/publish")
    assert published["status"] == "OPEN"

    event_id = uuid.UUID(event["id"])
    registration = EventRegistration(
        event_id=event_id,
        volunteer_user_id=events["users"]["volunteer"],
        status="CANCELLED",
        registered_at=datetime.now(UTC) - timedelta(minutes=1),
        cancelled_at=datetime.now(UTC),
        cancellation_reason="Schedule conflict",
    )
    db = events["db"]
    db.add(registration)
    await db.commit()
    registration_id = registration.id

    listing = await flows.call(events, "GET", "/events")
    row = next(item for item in listing if item["id"] == event["id"])
    assert row["registered_count"] == 0
    assert row["has_protected_history"] is True
    await flows.call(events, "POST", f"{path}/unpublish", expected=409)
    await flows.call(events, "DELETE", path, expected=409)
    assert await db.get(EventRegistration, registration_id) is not None

    empty = await published_event(events)
    await flows.call(events, "DELETE", f"/events/{empty['id']}")
    await flows.call(events, "GET", f"/events/{empty['id']}", expected=404)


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
    stale = await w["client"].request(
        "DELETE",
        f"/api/v1{path}",
        json={"version": row["version"]},
        headers=w["headers"]["admin"],
    )
    assert stale.status_code == 409
    removed = await w["client"].request(
        "DELETE",
        f"/api/v1{path}",
        json={"version": added["version"]},
        headers=w["headers"]["admin"],
    )
    assert removed.status_code == 204
    await flows.call(w, "GET", path, expected=404)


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
    directory_rows = await flows.call(
        w,
        "GET",
        f"/admin/volunteers?skill_id={skill.id}&min_hours=4&max_hours=6&page_size=1",
    )
    assert [row["user_id"] for row in directory_rows] == [str(w["users"]["volunteer"])]
    assert not await flows.call(w, "GET", f"{path}?skill_id={skill.id}&min_hours=6")
    zero = await flows.call(w, "GET", f"{path}?max_hours=0")
    assert str(w["users"]["other_volunteer"]) in [row["user_id"] for row in zero]
    await flows.call(w, "GET", f"{path}?min_hours=6&max_hours=5", expected=422)
    await flows.call(w, "GET", f"{path}?min_hours=-1", expected=422)
    volunteer = await db.get(User, w["users"]["volunteer"])
    volunteer.status = UserStatus.SUSPENDED
    await db.commit()
    assert not await flows.call(w, "GET", f"{path}?skill_id={skill.id}")


async def test_shortlist_filters_current_location_and_active_membership(events):
    from app.modules.organizations.models import OrganizationMembership

    w = events
    db = w["db"]
    area_id = uuid.UUID(w["area"])
    child = await db.scalar(
        select(Location).where(Location.parent_id == area_id).limit(1)
    )
    assert child is not None
    profile = await db.get(UserProfile, w["users"]["volunteer"])
    profile.country_id = child.country_id
    profile.location_id = child.id
    org = await flows.organization(w)
    db.add(
        OrganizationMembership(
            user_id=w["users"]["volunteer"],
            organization_id=uuid.UUID(org["id"]),
            status="ACTIVE",
            is_primary=False,
        )
    )
    db.add(
        OrganizationMembership(
            user_id=w["users"]["other_volunteer"],
            organization_id=uuid.UUID(org["id"]),
            status="PENDING",
            is_primary=False,
        )
    )
    await db.commit()
    shortlist = await flows.call(
        w, "POST", "/volunteer-shortlists", {"name": "Location filters"}, expected=201
    )
    path = f"/volunteer-shortlists/{shortlist['id']}/volunteers"
    rows = await flows.call(
        w,
        "GET",
        f"{path}?country_id={child.country_id}&location_id={area_id}&organization_id={org['id']}&page_size=1",
    )
    assert [row["user_id"] for row in rows] == [str(w["users"]["volunteer"])]
    rows = await flows.call(w, "GET", f"{path}?organization_id={org['id']}")
    assert str(w["users"]["other_volunteer"]) not in [row["user_id"] for row in rows]
    assert not await flows.call(w, "GET", f"{path}?country_id={uuid.uuid4()}")


async def test_shortlist_age_and_qualification_filters(events, monkeypatch):
    from app.modules.qualifications.models import Qualification

    w = events
    db = w["db"]
    monkeypatch.setattr(
        "app.modules.volunteer_shortlists.repositories.shortlists.business_today",
        lambda: date(2025, 2, 28),
    )
    monkeypatch.setattr(
        "app.modules.volunteers.repositories.directory.business_today",
        lambda: date(2025, 2, 28),
    )
    qualification = Qualification(name=f"Qualification {uuid.uuid4()}")
    db.add(qualification)
    await db.flush()
    profile = await db.get(UserProfile, w["users"]["volunteer"])
    profile.date_of_birth = date(2000, 2, 29)
    profile.programme_id = uuid.uuid4()
    profile.programme_created_at = profile.programme_updated_at = datetime.now(UTC)
    profile.qualification_id = qualification.id
    await db.commit()
    shortlist = await flows.call(
        w,
        "POST",
        "/volunteer-shortlists",
        {"name": "Age and qualification"},
        expected=201,
    )
    path = f"/volunteer-shortlists/{shortlist['id']}/volunteers"
    rows = await flows.call(
        w, "GET", f"{path}?min_age=24&max_age=24&qualification_id={qualification.id}"
    )
    assert [row["user_id"] for row in rows] == [str(profile.user_id)]
    directory_rows = await flows.call(
        w,
        "GET",
        f"/admin/volunteers?min_age=24&max_age=24&qualification_id={qualification.id}",
    )
    assert [row["user_id"] for row in directory_rows] == [str(profile.user_id)]
    assert not await flows.call(
        w, "GET", f"{path}?min_age=25&qualification_id={qualification.id}"
    )
    await flows.call(w, "GET", f"{path}?min_age=25&max_age=24", expected=422)
    await flows.call(w, "GET", f"{path}?max_age=121", expected=422)
    monkeypatch.setattr(
        "app.modules.volunteer_shortlists.repositories.shortlists.business_today",
        lambda: date(2025, 3, 1),
    )
    rows = await flows.call(
        w, "GET", f"{path}?min_age=25&max_age=25&qualification_id={qualification.id}"
    )
    assert [row["user_id"] for row in rows] == [str(profile.user_id)]


async def test_cluster_report_corrections_and_periodic_handoff(events):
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

    async def tracked(status, user):
        rows = await flows.call(
            w, "GET", f"/events/reports?report_status={status}", as_user=user
        )
        return next(row for row in rows if row["event_id"] == str(event.id))

    for user in ("other_volunteer", "other_applicant", "admin"):
        missing = await tracked("NOT_SUBMITTED", user)
        assert missing["report_id"] is None and missing["submitted_at"] is None
        assert missing["can_edit"] == (user == "other_volunteer")
        summary = await flows.call(w, "GET", "/events/reports/summary", as_user=user)
        assert summary["not_submitted"] >= 1
        assert summary["total"] == sum(
            summary[k] for k in ("not_submitted", "draft", "returned", "submitted")
        )
        for key in ("not_submitted", "draft", "returned", "submitted"):
            listed = await flows.call(
                w,
                "GET",
                f"/events/reports?page_size=100&report_status={key.upper()}",
                as_user=user,
            )
            assert summary[key] == len(listed)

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
    private = await tracked("DRAFT", "other_applicant")
    assert not private["can_open"] and private["report_id"] is None
    assert private["submitted_by_name"] is None and private["review_comment"] is None
    assert (await tracked("DRAFT", "other_volunteer"))["can_open"]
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
    assert report["revision_action"] == "WITHDRAW"
    report_path = f"/events/{event.id}/report"
    period = event.start_at.date().isoformat()
    revision_path = f"{report_path}/revision"
    withdraw = {"action": "WITHDRAW", "submitted_at": report["submitted_at"]}
    draft = await flows.call(
        w, "POST", revision_path, withdraw, as_user="other_volunteer"
    )
    assert draft["status"] == "DRAFT" and draft["is_revision"]
    await flows.call(
        w,
        "DELETE",
        report_path,
        as_user="other_volunteer",
        expected=409,
    )
    assert draft["event_summary"] == report["event_summary"]
    revised = await flows.call(
        w,
        "PUT",
        report_path,
        {
            "event_summary": "Corrected activity.",
            "results_challenges": "Participants completed the activity.",
        },
        as_user="other_volunteer",
    )
    assert revised["resubmitted_at"] == revised["submitted_at"]
    assert revised["last_edited_at"] and revised["workflow_stage"] == "DZONGKHAG_REVIEW"
    assert revised["revision_action"] == "WITHDRAW"
    await flows.call(
        w, "POST", revision_path, withdraw, as_user="other_volunteer", expected=409
    )
    sent = await db.scalars(
        text("""
        SELECT m.type FROM notification_messages m JOIN notification_receipts n ON m.id=n.message_id
        WHERE n.user_id=:reviewer AND n.in_app AND m.idempotency_key LIKE :prefix
    """),
        {"reviewer": dzongkhag_id, "prefix": f"event-report:{report['id']}:%"},
    )
    assert set(sent) == {"EVENT_REPORT_WITHDRAW"}
    requests = await db.scalars(
        select(WorkflowEvent.payload)
        .where(WorkflowEvent.topic == "event_report.REVIEW_REQUIRED")
        .order_by(WorkflowEvent.created_at)
    )
    assert [(item["revised"], item["unassigned"]) for item in requests] == [
        (False, False),
        (True, False),
    ]
    assert (
        await db.scalar(
            text(
                "SELECT submission_history->0->>'event_summary' FROM event_reports WHERE id=:id"
            ),
            {"id": uuid.UUID(report["id"])},
        )
        == report["event_summary"]
    )
    transition_path = f"/admin/reports/{report['id']}/transition"
    rows = await flows.call(
        w, "GET", "/events/reports?report_status=SUBMITTED", as_user="other_applicant"
    )
    assert any(
        row["report_id"] == report["id"] and row["report_status"] == "SUBMITTED"
        for row in rows
    )
    review = await flows.call(w, "GET", report_path, as_user="other_applicant")
    assert review["can_return"]
    await flows.call(w, "GET", f"/events/{event.id}", as_user="other_applicant")
    await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "RETURN", "comment": "Clarify outcome."},
        expected=403,
    )
    returned = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "RETURN", "comment": "Add the outcome evidence."},
        as_user="other_applicant",
    )
    corrections = await tracked("RETURNED", "other_volunteer")
    assert corrections["can_edit"] and not corrections["can_return"]
    assert returned["status"] == "RETURNED"
    returned_email = await db.scalar(
        select(EmailJob)
        .join(NotificationReceipt, NotificationReceipt.email_job_id == EmailJob.id)
        .join(NotificationMessage)
        .where(NotificationMessage.type == "EVENT_REPORT_RETURN")
    )
    assert returned_email.recipient_user_id == w["users"]["other_volunteer"]
    settings = config(email_from_address="sender@example.com")
    message = await render(db, returned_email, settings)
    assert message["Subject"].startswith("Report needs corrections: ")
    content = message.get_body(preferencelist=("plain",)).get_content()
    assert f"/dashboard/events/{event.id}?tab=report" in content
    assert "Event: " in content and "Add the outcome evidence" not in content
    await flows.call(
        w,
        "PUT",
        report_path,
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "Participants completed the activity with verified attendance.",
        },
        as_user="other_volunteer",
    )
    with pytest.raises(SuppressedEmail):
        await render(db, returned_email, settings)
    await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "FORWARD"},
        expected=409,
        as_user="other_applicant",
    )
    resubmitted = await flows.call(w, "GET", report_path, as_user="other_volunteer")
    assert resubmitted["revision_action"] == "WITHDRAW"
    await flows.call(
        w,
        "POST",
        revision_path,
        {"action": "REQUEST_CHANGES", "submitted_at": resubmitted["submitted_at"]},
        as_user="other_volunteer",
        expected=422,
    )
    reopened = await flows.call(
        w,
        "POST",
        revision_path,
        {"action": "WITHDRAW", "submitted_at": resubmitted["submitted_at"]},
        as_user="other_volunteer",
    )
    assert reopened["status"] == "DRAFT"
    resubmitted = await flows.call(
        w,
        "PUT",
        report_path,
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "Participants completed the activity with verified attendance.",
        },
        as_user="other_volunteer",
    )
    assert resubmitted["workflow_stage"] == "DZONGKHAG_REVIEW"
    returned_again = await flows.call(
        w,
        "POST",
        transition_path,
        {"action": "RETURN", "comment": "Clarify the final outcome."},
        as_user="other_applicant",
    )
    assert returned_again["status"] == "RETURNED"
    await flows.call(
        w,
        "PUT",
        report_path,
        {
            "event_summary": "Delivered the activity.",
            "results_challenges": "The final outcome was documented and checked.",
        },
        as_user="other_volunteer",
    )
    await flows.call(w, "POST", transition_path, {"action": "APPROVE"}, expected=409)
    complete = await flows.call(w, "GET", report_path, as_user="other_volunteer")
    assert complete["status"] == "SUBMITTED"
    history = complete["activity"]
    assert sum(item["action"] == "submit" for item in history) == 1
    assert sum(item["action"] == "resubmit" for item in history) == 4
    assert [item["action"] for item in history] == [
        "submit",
        "resubmit",
        "return",
        "resubmit",
        "resubmit",
        "return",
        "resubmit",
    ]
    assert history[2]["reason"] == "Add the outcome evidence."
    assert history[5]["reason"] == "Clarify the final outcome."
    assert history[-1]["changes"] == [
        {
            "field": "results_challenges",
            "previous": resubmitted["results_challenges"],
            "updated": complete["results_challenges"],
        }
    ]
    assert "submission_history" not in complete

    # Every step is staged for the audit worker at the time shown in the timeline.
    staged = list(
        await db.scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_id"].astext == complete["id"]
            )
        )
    )
    assert "withdraw" in {event["action"] for event in staged}
    timeline = [item for item in staged if item["action"] in {"submit", "resubmit"}]
    timeline += [item for item in staged if item["action"] == "return"]
    assert {
        (event["action"], datetime.fromisoformat(event["created_at"]))
        for event in timeline
    } == {
        (item["action"], datetime.fromisoformat(item["occurred_at"]))
        for item in history
    }
    # Audit retention must not erase the history shown on the report.
    await db.execute(
        delete(AuditOutbox).where(
            AuditOutbox.payload["entity_id"].astext == complete["id"]
        )
    )
    await db.commit()
    reread = await flows.call(w, "GET", report_path, as_user="other_volunteer")
    assert reread["activity"] == history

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

    district = await published_event(w, as_user="other_applicant")
    district_path = f"/events/{district['id']}"
    await flows.call(w, "POST", district_path + "/review", {"decision": "APPROVE"})
    activity = await db.get(Event, uuid.UUID(district["id"]))
    activity.start_at = now - timedelta(hours=3)
    activity.end_at = now - timedelta(hours=2)
    activity.registration_closes_at = activity.start_at
    await db.commit()
    district_report = await flows.call(
        w,
        "PUT",
        district_path + "/report",
        {
            "event_summary": "District workshop",
            "results_challenges": "Documented findings.",
        },
        as_user="other_applicant",
    )
    assert district_report["workflow_stage"] == "ADMIN_REVIEW"
    review = await flows.call(w, "GET", district_path + "/report")
    assert review["can_return"]
    change = f"/admin/reports/{review['id']}/transition"
    request = {"action": "RETURN", "comment": "Please clarify the findings."}
    await flows.call(
        w,
        "POST",
        change,
        {**request, "submitted_at": activity.start_at.isoformat()},
        expected=409,
    )
    returned = await flows.call(
        w, "POST", change, {**request, "submitted_at": review["submitted_at"]}
    )
    assert returned["status"] == "RETURNED"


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


def configure_certificate_signing(w, monkeypatch):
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
    from app.modules.events.services import certificate_generation, certificate_signing
    from app.modules.events.services import (
        certificate_signatures as certificate_issuance,
    )

    monkeypatch.setattr(certificate_issuance, "get_settings", lambda: w["settings"])
    monkeypatch.setattr(certificate_signing, "get_settings", lambda: w["settings"])
    rendered = []

    async def render_pdfs(documents, *, landscape=True):
        # Rendering runs with no transaction open, so no row lock is held.
        assert not w["db"].in_transaction()
        assert all("Certificate ID" in document for document in documents)
        rendered.extend(documents)
        return [
            b"%PDF-test\n" + hashlib.sha256(document.encode()).hexdigest().encode()
            for document in documents
        ]

    monkeypatch.setattr(certificate_generation, "render_certificate_pdfs", render_pdfs)
    return rendered


async def add_certificate_request_coordinator(w):
    db = w["db"]
    coordinator = await db.get(User, w["users"]["applicant"])
    coordinator_role = await db.scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    await assign_account_role(db, coordinator.id, coordinator_role)
    assignment = AdministrativeAreaCoordinatorAssignment(
        user_id=coordinator.id,
        administrative_area_id=uuid.UUID(w["area"]),
        started_at=datetime.now(UTC) - timedelta(days=1),
        assigned_by_user_id=w["users"]["admin"],
        source="ADMIN_MANUAL",
    )
    db.add(assignment)
    await db.commit()
    return coordinator


async def grant_certificate_request_scope(w, path, coordinator):
    await flows.call(
        w,
        "POST",
        f"{path}/coordinator-contributions",
        {"user_id": str(coordinator.id), "manages_event": True},
    )


async def test_attendance_feedback_report_and_certificate(events, monkeypatch):
    w = events
    published = await published_event(w)
    db = w["db"]
    event = await db.get(Event, uuid.UUID(published["id"]))
    path = f"/events/{event.id}"
    coordinator = await add_certificate_request_coordinator(w)
    coordinator_id = coordinator.id
    await grant_certificate_request_scope(w, path, coordinator)
    await flows.call(
        w,
        "POST",
        f"{path}/certificate-requests",
        {"rationale": "Recognize verified service."},
        as_user="applicant",
        expected=409,
    )
    await flows.call(w, "POST", f"{path}/certificates/issue", expected=404)
    w["settings"].onboarding_consent_policy = "NONE"
    w["settings"].onboarding_allow_independent_volunteers = True
    registered = await flows.call(
        w,
        "POST",
        f"/events/{event.id}/registrations",
        as_user="volunteer",
        expected=201,
    )
    registration = await db.get(EventRegistration, uuid.UUID(registered["id"]))
    qrs = await flows.call(w, "GET", f"/events/{event.id}/attendance-qr")
    assert qrs["check_in"]["payload"] != qrs["check_out"]["payload"]
    from app.modules.events.services.reminders import (
        send_upcoming_attendance_scan_reminders,
    )

    reminder_window = event.start_at - timedelta(hours=12)
    assert (
        await send_upcoming_attendance_scan_reminders(db, current_time=reminder_window)
        == 1
    )
    assert (
        await send_upcoming_attendance_scan_reminders(db, current_time=reminder_window)
        == 0
    )
    now = datetime.now(UTC)
    event.start_at = now - timedelta(hours=1)
    event.end_at = now + timedelta(hours=1)
    event.registration_closes_at = now - timedelta(hours=2)
    await db.commit()
    for action, expected_status in [
        ("CHECK_IN", "NOT_MARKED"),
        ("CHECK_OUT", "NOT_MARKED"),
    ]:
        scanned = await flows.call(
            w,
            "POST",
            "/events/attendance/scan",
            {"qr_payload": qrs[action.lower()]["payload"]},
            as_user="volunteer",
        )
        assert scanned["attendance_status"] == expected_status
    event.end_at = datetime.now(UTC) - timedelta(seconds=1)
    await db.commit()
    assert (
        await flows.call(
            w,
            "POST",
            "/events/attendance/scan",
            {"qr_payload": qrs["check_out"]["payload"]},
            as_user="volunteer",
        )
        == scanned
    )
    from app.modules.service_hours.models import ServiceHourRecord

    hours_record = await db.scalar(
        select(ServiceHourRecord).where(
            ServiceHourRecord.registration_id == registration.id
        )
    )
    assert scanned["attendance_review_required"] is True
    assert hours_record is None
    attendance_path = f"{path}/participants/{registration.id}/attendance"
    await flows.call(w, "PATCH", attendance_path, {"action": "PRESENT"})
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
    [submitted] = (
        await db.scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["action"].astext == "EVENT_FEEDBACK_SUBMITTED",
                AuditOutbox.payload["entity_id"].astext == str(event.id),
            )
        )
    ).all()
    assert submitted["actor_user_id"] == str(w["users"]["volunteer"])
    assert "Helpful session" not in str(submitted)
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
    direct = await flows.call(w, "GET", f"/events/{event.id}/report")
    assert direct["workflow_stage"] == "ADMIN_REVIEW"
    assert direct["revision_action"] == "WITHDRAW"
    # The scheduled reconciliation marks the ended event completed.
    event.status = "COMPLETED"
    await db.commit()
    reports = await flows.call(w, "GET", "/events/reports")
    assert any(row["event_id"] == str(event.id) for row in reports)
    exported = await w["client"].get(
        f"/api/v1/events/{event.id}/report/export", headers=w["headers"]["admin"]
    )
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as document:
        assert b"Participants learned together" in document.read("word/document.xml")
    configure_certificate_signing(w, monkeypatch)
    from app.modules.events.services.certificate_generation import (
        generate_next_event_certificate,
        reconcile_certificates,
    )

    request_path = f"{path}/certificate-requests"
    rationale = {"rationale": "Recognize verified volunteer service."}
    assert (await flows.call(w, "GET", request_path, as_user="admin"))["can_request"]
    await flows.call(
        w, "POST", request_path, rationale, as_user="volunteer", expected=403
    )
    await flows.call(
        w,
        "POST",
        f"{path}/coordinator-contributions",
        {"user_id": str(coordinator.id), "manages_event": False},
    )
    await flows.call(
        w, "POST", request_path, rationale, as_user="applicant", expected=404
    )
    await grant_certificate_request_scope(w, path, coordinator)
    await flows.call(w, "PATCH", attendance_path, {"action": "ABSENT"})
    assert (await flows.call(w, "GET", request_path, as_user="applicant"))[
        "eligible_recipient_count"
    ] == 0
    await flows.call(
        w, "POST", request_path, rationale, as_user="applicant", expected=409
    )
    await flows.call(w, "PATCH", attendance_path, {"action": "PRESENT"})

    submitted = await flows.call(
        w, "POST", request_path, rationale, as_user="applicant"
    )
    assert submitted["requested_recipient_count"] == 1
    assert (await flows.call(w, "POST", request_path, rationale, as_user="applicant"))[
        "id"
    ] == submitted["id"]
    assert (await flows.call(w, "POST", request_path, rationale, as_user="admin"))[
        "id"
    ] == submitted["id"]
    review_path = f"/events/certificate-requests/{submitted['id']}"
    from app.modules.notifications.models import (
        NotificationMessage,
        NotificationReceipt,
    )
    from app.modules.notifications.services.dispatch import dispatch_batch

    await dispatch_batch(db, w["settings"])
    asked = (
        await db.execute(
            select(NotificationReceipt.user_id, NotificationMessage.action_path)
            .join(NotificationMessage)
            .where(NotificationMessage.type == "certificate_request.REVIEW_REQUIRED")
        )
    ).all()
    assert (w["users"]["admin"], f"/dashboard{review_path}".replace("/events", "")) in [
        tuple(row) for row in asked
    ]
    assert w["users"]["applicant"] not in {row.user_id for row in asked}
    review = await flows.call(w, "GET", review_path)
    assert any(
        row["id"] == submitted["id"]
        for row in await flows.call(
            w, "GET", "/events/certificate-requests?status=PENDING"
        )
    )
    await flows.call(
        w,
        "POST",
        f"{review_path}/approve",
        {"recipient_version": review["recipient_version"]},
        as_user="applicant",
        expected=403,
    )
    await flows.call(w, "POST", f"{review_path}/reject", {"reason": "  "}, expected=422)
    await flows.call(
        w,
        "POST",
        f"{review_path}/reject",
        {"reason": "Explain the benefit to volunteers."},
    )
    latest = (await flows.call(w, "GET", request_path, as_user="applicant"))["history"][
        0
    ]
    assert latest["status"] == "REJECTED" and latest["rejection_reason"]
    submitted = await flows.call(
        w, "POST", request_path, rationale, as_user="applicant"
    )
    assert submitted["id"] != latest["id"]

    review_path = f"/events/certificate-requests/{submitted['id']}"
    review = await flows.call(w, "GET", review_path)
    assert review["eligible_recipient_count"] == 1
    await flows.call(w, "PATCH", attendance_path, {"action": "ABSENT"})
    await flows.call(
        w,
        "POST",
        f"{review_path}/approve",
        {"recipient_version": review["recipient_version"]},
        expected=409,
    )
    await flows.call(w, "PATCH", attendance_path, {"action": "PRESENT"})
    review = await flows.call(w, "GET", review_path)
    approved = await flows.call(
        w,
        "POST",
        f"{review_path}/approve",
        {"recipient_version": review["recipient_version"]},
    )
    assert approved["status"] == "ISSUING" and approved["approved_recipient_count"] == 1
    await flows.call(
        w, "GET", f"{path}/certificate/me", as_user="volunteer", expected=404
    )
    assert await generate_next_event_certificate(db)
    # Signed but its PDF is not stored yet: hidden from the volunteer and public.
    assert (await flows.call(w, "GET", review_path))["status"] == "ISSUING"
    await flows.call(
        w, "GET", f"{path}/certificate/me", as_user="volunteer", expected=404
    )
    await reconcile_certificates(db)
    assert (await flows.call(w, "GET", review_path))["status"] == "ISSUED"
    assert (
        await flows.call(
            w,
            "POST",
            f"{review_path}/approve",
            {"recipient_version": review["recipient_version"]},
        )
    )["id"] == approved["id"]
    from app.modules.audit.models import AuditLog
    from app.modules.notifications.models import (
        NotificationMessage,
        NotificationReceipt,
    )

    await db.commit()
    await drain_batch(db)
    request_audit = (
        await db.execute(
            select(AuditLog.action, AuditLog.actor_user_id).where(
                AuditLog.entity_type == "event_certificate_request",
                AuditLog.entity_id == uuid.UUID(approved["id"]),
            )
        )
    ).all()
    assert len(request_audit) == 3
    assert set(request_audit) == {
        ("request", coordinator_id),
        ("approved", w["users"]["admin"]),
        ("issued", None),
    }
    delivered = (
        await db.execute(
            select(
                NotificationMessage.type,
                NotificationReceipt.user_id,
                NotificationReceipt.email_job_id.is_not(None),
            )
            .join(NotificationReceipt)
            .where(
                NotificationMessage.type.in_(
                    (
                        "EVENT_CERTIFICATES_REJECTED",
                        "EVENT_CERTIFICATES_APPROVED",
                        "CERTIFICATE_READY",
                    )
                )
            )
        )
    ).all()
    assert set(delivered) == {
        ("EVENT_CERTIFICATES_REJECTED", coordinator_id, True),
        ("EVENT_CERTIFICATES_APPROVED", coordinator_id, False),
        ("CERTIFICATE_READY", w["users"]["volunteer"], True),
    }

    certificate = await flows.call(
        w, "GET", f"/events/{event.id}/certificate/me", as_user="volunteer"
    )
    code = certificate["certificate_code"]
    assert code.startswith("YVIA-") and "event_id" not in certificate
    assert certificate["verification_url"].endswith(f"/verify/{code}")
    pdf = await w["client"].get(
        f"/api/v1{path}/certificate/me/pdf", headers=w["headers"]["volunteer"]
    )
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    again = await w["client"].get(
        f"/api/v1{path}/certificate/me/pdf", headers=w["headers"]["volunteer"]
    )
    assert again.content == pdf.content  # stored once, never re-rendered
    from app.modules.events.models import EventCertificate

    issued = await db.scalar(
        select(EventCertificate).where(
            EventCertificate.registration_id == uuid.UUID(registered["id"])
        )
    )
    assert issued.pdf_sha256 == hashlib.sha256(pdf.content).hexdigest()
    assert issued.snapshot["schema_version"] == 2
    assert "base64" not in str(issued.snapshot)
    listed = await flows.call(w, "GET", f"{path}/certificates")
    assert [row["certificate_code"] for row in listed] == [code]
    await flows.call(
        w, "GET", f"{path}/certificates", as_user="volunteer", expected=403
    )
    everything = await flows.call(w, "GET", f"/events/certificates?search={code}")
    assert [row["id"] for row in everything] == [str(issued.id)]
    report_date = (
        issued.issued_at.astimezone(ZoneInfo("Asia/Thimphu")).date().isoformat()
    )
    skills = await flows.call(
        w,
        "GET",
        f"/admin/reports/skills?date_from={report_date}&date_to={report_date}",
    )
    assert any(row["id"] == str(issued.id) for row in skills)
    overview = await flows.call(
        w,
        "GET",
        f"/admin/reports/overview?date_from={report_date}&date_to={report_date}",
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
        f"/api/v1/events/certificates/verify/{code.lower().replace('-', ' ')}"
    )
    assert verification.status_code == 200
    data = verification.json()["data"]
    assert data["status"] == "VALID" and data["certificate_code"] == code
    assert data["pdf_sha256"] == issued.pdf_sha256
    assert "cid_hash" not in data and "volunteer_cid" not in data
    legacy_link = await w["client"].get(
        f"/api/v1/events/certificates/verify/{issued.id}"
    )
    assert legacy_link.json()["data"]["certificate_code"] == code
    unknown = await w["client"].get(
        "/api/v1/events/certificates/verify/YVIA-2026-ZZZZ-ZZZZ"
    )
    assert unknown.status_code == 404
    await flows.call(w, "PATCH", attendance_path, {"action": "ABSENT"})
    after_correction = await flows.call(
        w, "GET", "/me/service-hours", as_user="volunteer"
    )
    assert float(after_correction["verified_hours"]) == 0
    unchanged = await flows.call(
        w, "GET", f"{path}/certificate/me", as_user="volunteer"
    )
    assert unchanged["certificate_code"] == certificate["certificate_code"]
    assert unchanged["verified_hours"] == certificate["verified_hours"]
    private_view = await flows.call(
        w, "GET", f"{path}/volunteer-view", as_user="volunteer"
    )
    assert private_view["current_user_has_certificate"] is True
    await flows.call(
        w, "GET", f"{path}/certificate/me", as_user="other_volunteer", expected=404
    )
    verification = await w["client"].get(f"/api/v1/events/certificates/verify/{code}")
    assert verification.json()["data"]["status"] == "VALID"
    identity = await w["client"].post(
        f"/api/v1/events/certificates/{issued.id}/verify-cid",
        json={"cid": "12345678901"},
    )
    assert identity.status_code == 401
    cid_path = f"/events/certificates/{issued.id}/verify-cid"
    checked = await flows.call(w, "POST", cid_path, {"cid": "98765432109"})
    assert checked["matches"] is False
    [check] = (
        await db.scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["action"].astext == "CERTIFICATE_CID_CHECKED"
            )
        )
    ).all()
    assert check["entity_id"] == str(issued.id)
    assert check["changes"] == {"matched": False}
    assert "98765432109" not in str(check)
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{issued.id}/revoke",
        {"reason": "Correcting the issued certificate"},
        as_user="volunteer",
        expected=404,
    )
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{issued.id}/revoke",
        {"reason": "Correcting the issued certificate"},
    )
    verification = await w["client"].get(f"/api/v1/events/certificates/verify/{code}")
    data = verification.json()["data"]
    assert data["status"] == "REVOKED" and data["revoked_at"]
    assert "Correcting" not in verification.text
    await flows.call(
        w, "GET", f"{path}/certificate/me", as_user="volunteer", expected=404
    )
    revoked_notice = await db.scalar(
        select(NotificationReceipt.user_id)
        .join(NotificationMessage)
        .where(NotificationMessage.type == "CERTIFICATE_REVOKED")
    )
    assert revoked_notice == w["users"]["volunteer"]


async def test_certificate_generation_retries_preserve_approved_recipients_and_badge_awards(
    events, monkeypatch
):
    from app.modules.events.models import EventCertificate
    from app.modules.events.services import certificate_generation
    from app.modules.service_hours.models import VolunteerAward
    from tests.support.badges import payload

    w = events
    db = w["db"]
    configure_certificate_signing(w, monkeypatch)
    w["settings"].onboarding_consent_policy = "NONE"
    w["settings"].onboarding_allow_independent_volunteers = True
    other = await db.get(UserProfile, w["users"]["other_volunteer"])
    other.nationality_country_id = uuid.UUID(w["country"])
    other.cid_status = "NO_CID"
    await db.commit()
    now = datetime.now(UTC)
    rule = payload(
        name="Certified volunteer service",
        threshold_value="2",
        effective_at=(now - timedelta(days=1)).isoformat(),
    )
    off_rule = {**rule, "name": "Badge without a certificate"}
    off = await flows.call(w, "POST", "/badge-rules", off_rule, expected=201)
    assert off["award_certificate_when_earned"] is False
    on = await flows.call(
        w,
        "POST",
        "/badge-rules",
        {**rule, "award_certificate_when_earned": True},
        expected=201,
    )
    event = await published_event(w, audience={"certificate_release_enabled": True})
    assert "certificate_release_enabled" not in event
    path = f"/events/{event['id']}"
    registrations = [
        await flows.call(w, "POST", f"{path}/registrations", as_user=user, expected=201)
        for user in ("volunteer", "other_volunteer")
    ]
    record = await db.get(Event, uuid.UUID(event["id"]))
    record.start_at = now - timedelta(hours=2)
    record.end_at = now - timedelta(hours=1)
    record.registration_closes_at = now - timedelta(hours=3)
    await db.commit()
    for registration in registrations:
        attendance = f"{path}/participants/{registration['id']}/attendance"
        await flows.call(w, "PATCH", attendance, {"action": "PRESENT"})
        await flows.call(w, "PATCH", attendance, {"action": "PRESENT"})

    await flows.call(
        w,
        "PUT",
        f"/badge-rules/{off['id']}",
        {**off_rule, "award_certificate_when_earned": True},
    )
    await flows.call(
        w,
        "PUT",
        f"/badge-rules/{on['id']}",
        {
            **rule,
            "name": "Renamed after the award",
            "award_certificate_when_earned": False,
        },
    )
    progress = await flows.call(w, "GET", "/me/service-hours", as_user="volunteer")
    statuses = {
        badge["name"]: badge["certificate_status"] for badge in progress["badges"]
    }
    assert statuses == {
        "Badge without a certificate": None,
        "Renamed after the award": "ISSUING",
    }
    award = next(
        badge["id"] for badge in progress["badges"] if badge["certificate_status"]
    )

    coordinator = await add_certificate_request_coordinator(w)
    await grant_certificate_request_scope(w, path, coordinator)
    requests_path = f"{path}/certificate-requests"
    assert (await flows.call(w, "GET", requests_path, as_user="applicant"))[
        "direct_issue_recipient_version"
    ] is None
    preview = await flows.call(w, "GET", requests_path)
    assert preview["eligible_recipient_count"] == 2
    input_data = {
        "rationale": "Recognize the verified service of two volunteers.",
        "recipient_version": preview["direct_issue_recipient_version"],
    }
    assert input_data["recipient_version"]
    await flows.call(
        w,
        "POST",
        f"{requests_path}/issue",
        input_data,
        as_user="applicant",
        expected=403,
    )
    await flows.call(
        w,
        "POST",
        f"{requests_path}/issue",
        {**input_data, "recipient_version": "0" * 64},
        expected=409,
    )
    request = await flows.call(w, "POST", f"{requests_path}/issue", input_data)
    assert request["issued_directly"] and request["status"] == "ISSUING"
    assert request["approved_recipient_count"] == 2
    replay = await flows.call(w, "POST", f"{requests_path}/issue", input_data)
    assert replay["id"] == request["id"]
    review_path = f"/events/certificate-requests/{request['id']}"
    assert await certificate_generation.generate_next_event_certificate(db)
    assert await certificate_generation.generate_next_event_certificate(db)
    assert not await certificate_generation.generate_next_event_certificate(db)

    async def generation_failure(documents, *, landscape=True):
        return [RuntimeError("Synthetic renderer failure") for _ in documents]

    with monkeypatch.context() as broken:
        broken.setattr(
            certificate_generation, "render_certificate_pdfs", generation_failure
        )
        broken.setattr(certificate_generation, "PDF_ATTEMPTS_BEFORE_FAILURE", 1)
        assert await certificate_generation.render_pending_certificate_pdfs(db) == 2
    failed = await flows.call(w, "GET", review_path)
    assert (
        failed["status"],
        failed["issued_recipient_count"],
        failed["approved_recipient_count"],
    ) == ("FAILED", 2, 2)
    failures = select(NotificationMessage).where(
        NotificationMessage.type == "EVENT_CERTIFICATES_FAILED"
    )
    notice = (await db.scalars(failures)).one()  # One, although two PDFs failed.
    assert notice.action_path == f"/dashboard/certificate-requests/{request['id']}"
    receipt = (
        await db.scalars(
            select(NotificationReceipt).where(
                NotificationReceipt.message_id == notice.id
            )
        )
    ).one()
    assert receipt.user_id == w["users"]["admin"]
    assert receipt.in_app and receipt.email_job_id is None
    pending = list(
        await db.scalars(
            select(EventCertificate).where(EventCertificate.event_id == record.id)
        )
    )
    assert {row.pdf_status for row in pending} == {"PENDING"}
    assert all(row.pdf_attempts == 1 for row in pending)
    pending_library = await flows.call(
        w, "GET", "/events/certificates/me", as_user="volunteer"
    )
    assert all(item["kind"] != "EVENT" for item in pending_library)
    assert await db.scalar(
        select(VolunteerAward.id).where(VolunteerAward.id == uuid.UUID(award))
    )
    await flows.call(
        w, "POST", f"{review_path}/retry", as_user="volunteer", expected=403
    )
    await flows.call(w, "POST", f"{review_path}/retry")
    await certificate_generation.reconcile_certificates(db)
    issued = await flows.call(w, "GET", review_path)
    assert (issued["status"], issued["issued_recipient_count"]) == ("ISSUED", 2)
    stored = list(
        await db.scalars(
            select(EventCertificate)
            .where(EventCertificate.event_id == record.id)
            .execution_options(populate_existing=True)
        )
    )
    assert {row.pdf_status for row in stored} == {"READY"}
    assert len({row.certificate_code for row in stored}) == 2

    await db.execute(
        update(VolunteerAward)
        .where(VolunteerAward.certificate_retry_at.is_not(None))
        .values(certificate_retry_at=now)
    )
    await db.commit()
    await certificate_generation.reconcile_certificates(db)
    assert not await certificate_generation.generate_next_badge_certificate(db)
    badge = await db.scalar(
        select(EventCertificate).where(
            EventCertificate.badge_award_id == uuid.UUID(award)
        )
    )
    assert badge.snapshot["kind"] == "BADGE"
    assert badge.snapshot["badge_name"] == rule["name"]
    assert badge.snapshot["statement"] == "for earning the volunteer badge"
    assert badge.pdf_status == "READY"
    verified = await flows.call(
        w,
        "GET",
        f"/events/certificates/verify/{badge.certificate_code}",
        as_user="anonymous",
    )
    assert (verified["status"], verified["badge_name"]) == ("VALID", rule["name"])
    endpoint = f"/api/v1/events/certificates/badges/{award}/pdf"
    downloaded = await w["client"].get(endpoint, headers=w["headers"]["volunteer"])
    assert downloaded.status_code == 200 and downloaded.content.startswith(b"%PDF-")
    assert (
        await w["client"].get(endpoint, headers=w["headers"]["other_volunteer"])
    ).status_code == 404
    mine = await flows.call(w, "GET", "/events/certificates/me", as_user="volunteer")
    assert {item["kind"] for item in mine} == {"EVENT", "BADGE"}
    own_event = next(item for item in mine if item["kind"] == "EVENT")
    assert own_event["event_title"] == event["title"]
    assert (
        await flows.call(w, "GET", "/events/certificates/me", as_user="admin")
    ) == []
    paged = await w["client"].get(
        "/api/v1/events/certificates/me?page_size=1",
        headers=w["headers"]["volunteer"],
    )
    assert paged.status_code == 200 and len(paged.json()["data"]) == 1
    assert paged.json()["meta"]["total_items"] == 2
    for item in mine:
        owner_pdf_path = f"/api/v1/events/certificates/me/{item['id']}/pdf?inline=true"
        owner_pdf = await w["client"].get(
            owner_pdf_path, headers=w["headers"]["volunteer"]
        )
        assert owner_pdf.status_code == 200 and owner_pdf.content.startswith(b"%PDF-")
        assert owner_pdf.headers["content-disposition"].startswith("inline;")
        assert (
            await w["client"].get(
                owner_pdf_path, headers=w["headers"]["other_volunteer"]
            )
        ).status_code == 404
    # Event managers cannot revoke badge certificates; certificates.revoke can.
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{badge.id}/revoke",
        {"reason": "Badge awarded in error"},
        as_user="applicant",
        expected=404,
    )
    await flows.call(
        w,
        "POST",
        f"/events/certificates/{badge.id}/revoke",
        {"reason": "Badge awarded in error"},
    )
    assert (
        await w["client"].get(endpoint, headers=w["headers"]["volunteer"])
    ).status_code == 404
    after_revocation = await flows.call(
        w, "GET", "/events/certificates/me", as_user="volunteer"
    )
    assert [item["id"] for item in after_revocation] == [own_event["id"]]


async def test_daily_attendance_review_correction_and_badge_threshold(
    events, monkeypatch
):
    from app.modules.events.services import attendance as attendance_service
    from app.modules.events.services import (
        attendance_finalization as attendance_finalization_service,
    )
    from app.modules.events.services import (
        attendance_imports as attendance_imports_service,
    )
    from app.modules.events.services import attendance_qr as attendance_qr_service
    from app.modules.events.services import attendance_scans as attendance_scans_service
    from app.modules.events.services import (
        event_change_requests as event_change_requests_service,
    )
    from app.modules.events.services import (
        event_draft_fields as event_draft_fields_service,
    )
    from app.modules.events.services import event_drafts as event_drafts_service
    from app.modules.events.services import event_edits as event_edits_service
    from app.modules.events.services import event_feedback as event_feedback_service
    from app.modules.events.services import event_lifecycle as event_lifecycle_service
    from app.modules.events.services import event_publishing as event_publishing_service
    from app.modules.events.services import (
        event_report_views as event_report_views_service,
    )
    from app.modules.events.services import event_reports as event_reports_service
    from app.modules.events.services import event_status as event_status_service
    from app.modules.events.services import opportunities as opportunities_service
    from app.modules.events.services import participation as participation_service
    from app.modules.events.services import registrations as registrations_service
    from app.modules.events.services import waitlist as waitlist_service
    from app.modules.service_hours.models import ServiceHourAction, ServiceHourRecord
    from app.modules.service_hours.services import badge_awards as badge_awards_service
    from app.modules.service_hours.services import (
        service_hours as service_hours_service,
    )
    from app.modules.service_hours.services import (
        volunteer_progress as volunteer_progress_service,
    )

    w = events
    db = w["db"]
    w["settings"].onboarding_consent_policy = "NONE"
    w["settings"].onboarding_allow_independent_volunteers = True
    other_profile = await db.get(UserProfile, w["users"]["other_volunteer"])
    other_profile.nationality_country_id = uuid.UUID(w["country"])
    other_profile.cid_status = "NO_CID"
    await db.commit()
    start = (datetime.now(ZoneInfo("Asia/Thimphu")) + timedelta(days=2)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    days = [start + timedelta(days=offset) for offset in range(3)]
    sessions = [
        {
            "start_at": day.isoformat(),
            "end_at": (day + timedelta(hours=2)).isoformat(),
            "service_hours": credit,
        }
        for day, credit in zip(days, (2, 1, 2), strict=True)
    ]
    event = await published_event(
        w,
        audience={
            "sessions": sessions,
            "start_at": sessions[0]["start_at"],
            "end_at": sessions[-1]["end_at"],
            "capacity": None,
        },
    )
    path = f"/events/{event['id']}"
    registration = await flows.call(
        w, "POST", f"{path}/registrations", as_user="volunteer", expected=201
    )
    other = await flows.call(
        w, "POST", f"{path}/registrations", as_user="other_volunteer", expected=201
    )
    roster_path = f"{path}/participants/{registration['id']}"
    qrs = (await flows.call(w, "GET", f"{path}/attendance-qr"))["sessions"]
    assert len(qrs) == 3
    assert (
        len(
            {
                day[action]["payload"]
                for day in qrs
                for action in ("check_in", "check_out")
            }
        )
        == 6
    )
    assert [day["session_date"] for day in qrs] == [
        day.date().isoformat() for day in days
    ]
    for day in qrs:
        for action in ("check_in", "check_out"):
            pdf = base64.b64decode(day[action]["pdf_data_url"].split(",", 1)[1])
            assert pdf.startswith(b"%PDF")
            assert day["session_date"].encode() in pdf
            assert event["title"].encode() in pdf
            assert (
                b"Check In QR code" if action == "check_in" else b"Check Out QR code"
            ) in pdf

    level = RecognitionLevel(code="DAILY_HOURS", name="Daily attendance badge")
    db.add(level)
    await db.flush()
    db.add(
        RecognitionRule(
            recognition_level_id=level.id,
            eligible_user_type="VOLUNTEER",
            measurement_type="VERIFIED_VOLUNTEER_HOURS",
            award_method="AUTOMATIC",
            threshold_value=3,
            effective_at=datetime.now(UTC) - timedelta(days=1),
        )
    )
    await db.commit()

    simulated_now = days[0] - timedelta(minutes=30, microseconds=1)

    class EventClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return simulated_now.astimezone(tz)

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
        monkeypatch.setattr(module, "datetime", EventClock)
    for module in (
        service_hours_service,
        badge_awards_service,
        volunteer_progress_service,
    ):
        monkeypatch.setattr(module, "datetime", EventClock)

    async def scan(index, action, *, expected=200):
        return await flows.call(
            w,
            "POST",
            "/events/attendance/scan",
            {"qr_payload": qrs[index][action]["payload"]},
            as_user="volunteer",
            expected=expected,
        )

    async def progress():
        return await flows.call(w, "GET", "/me/service-hours", as_user="volunteer")

    await scan(0, "check_in", expected=409)
    simulated_now = days[0]
    await scan(1, "check_in", expected=409)
    await scan(0, "check_out", expected=409)
    check_in = await scan(0, "check_in")
    assert check_in["session_date"] == qrs[0]["session_date"]
    assert check_in["attendance_status"] == "NOT_MARKED"
    simulated_now = days[0] + timedelta(hours=2)
    checkout = await scan(0, "check_out")
    assert checkout["check_in_at"] == check_in["check_in_at"]
    assert checkout["attendance_status"] == "NOT_MARKED"
    assert checkout["attendance_review_required"] is True
    assert float((await progress())["verified_hours"]) == 0
    await flows.call(
        w,
        "PATCH",
        f"{roster_path}/attendance",
        {"action": "PRESENT", "session_id": qrs[0]["session_id"]},
    )
    below = await progress()
    assert float(below["verified_hours"]) == 2
    assert not any(badge["name"] == level.name for badge in below["badges"])

    simulated_now = days[1] + timedelta(minutes=10)
    await scan(1, "check_in")
    simulated_now = days[2] + timedelta(hours=2, seconds=1)
    await scan(1, "check_out", expected=409)
    assert (await scan(0, "check_out"))["attendance_status"] == "PRESENT"

    own = await flows.call(w, "GET", "/events/my-participation", as_user="volunteer")
    assert next(row for row in own if row["event_id"] == event["id"])[
        "attendance_review_required"
    ]
    assert await attendance_finalization_service.finalize_due_event_attendance(db) == 1
    assert await attendance_finalization_service.finalize_due_event_attendance(db) == 0
    completed_event = await db.get(Event, uuid.UUID(event["id"]))
    assert completed_event.status == "COMPLETED"
    assert completed_event.attendance_finalized_at is not None
    finalized = await flows.call(w, "GET", roster_path)
    assert finalized["attendance_review_required"] is True
    assert [row["attendance_status"] for row in finalized["session_attendance"]] == [
        "PRESENT",
        "NOT_MARKED",
        "NOT_MARKED",
    ]
    assert (
        sum(
            row["attendance_review_required"] for row in finalized["session_attendance"]
        )
        == 2
    )
    pending = await progress()
    assert float(pending["verified_hours"]) == 2
    assert float(pending["pending_hours"]) == 1

    await flows.call(
        w,
        "PATCH",
        f"{roster_path}/attendance",
        {"action": "PRESENT", "session_id": qrs[1]["session_id"]},
    )
    await flows.call(
        w,
        "PATCH",
        f"{path}/participants/bulk-attendance",
        {
            "registration_ids": [registration["id"], other["id"]],
            "action": "ABSENT",
            "session_id": qrs[2]["session_id"],
        },
    )
    exact = await progress()
    assert float(exact["verified_hours"]) == 3 and float(exact["pending_hours"]) == 0
    awards = [badge["id"] for badge in exact["badges"] if badge["name"] == level.name]
    assert len(awards) == 1

    async def correct(action):
        return await flows.call(
            w,
            "PATCH",
            f"{roster_path}/attendance",
            {"action": action, "session_id": qrs[2]["session_id"]},
        )

    await correct("PRESENT")
    above = await progress()
    assert float(above["verified_hours"]) == 5
    assert [
        badge["id"] for badge in above["badges"] if badge["name"] == level.name
    ] == awards
    record = await db.scalar(
        select(ServiceHourRecord).where(
            ServiceHourRecord.registration_id == uuid.UUID(registration["id"])
        )
    )
    assert record is not None
    before_retry = list(
        await db.scalars(
            select(ServiceHourAction).where(
                ServiceHourAction.service_hour_record_id == record.id
            )
        )
    )
    await correct("PRESENT")
    assert len(
        list(
            await db.scalars(
                select(ServiceHourAction).where(
                    ServiceHourAction.service_hour_record_id == record.id
                )
            )
        )
    ) == len(before_retry)
    corrected = await correct("ABSENT")
    assert [row["attendance_status"] for row in corrected["session_attendance"]] == [
        "PRESENT",
        "PRESENT",
        "ABSENT",
    ]
    assert corrected["attendance_review_required"] is False
    assert float((await progress())["verified_hours"]) == 3

    await flows.call(
        w,
        "PATCH",
        f"{roster_path}/attendance",
        {"action": "ABSENT", "session_id": qrs[0]["session_id"]},
    )
    replay = await scan(0, "check_out")
    assert replay["check_out_at"] == checkout["check_out_at"]
    assert replay["attendance_status"] == "ABSENT"
    corrected_progress = await progress()
    assert float(corrected_progress["verified_hours"]) == 1
    assert [
        badge["id"]
        for badge in corrected_progress["badges"]
        if badge["name"] == level.name
    ] == awards
    await flows.call(w, "POST", f"{path}/archive", expected=409)
    deleted = await db.get(User, w["users"]["other_volunteer"])
    deleted.status = UserStatus.DEACTIVATED
    deleted.deleted_at = datetime.now(UTC)
    deleted.deleted_by_user_id = w["users"]["admin"]
    deleted.deletion_reason = "Synthetic account removed"
    await db.commit()
    assert (await flows.call(w, "POST", f"{path}/archive"))["status"] == "ARCHIVED"
    assert float((await progress())["verified_hours"]) == 1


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
    draft = {
        "kind": "EVENT",
        "template_name": "Community template",
        "design": "CLASSIC",
        "title": "Certificate of Participation",
        "statement": "for volunteering in",
        "signatories": [
            {
                "name": "Coordinator",
                "title": "Programme coordinator",
                "file_id": upload["file_id"],
            }
        ],
    }
    preview = await flows.call(
        w, "POST", "/events/certificate-templates/preview", draft
    )
    assert "Programme coordinator" in preview["html"]
    assert base64.b64encode(content).decode("ascii") in preview["html"]
    await flows.call(
        w,
        "POST",
        "/events/certificate-templates/preview",
        draft,
        as_user="volunteer",
        expected=403,
    )
    template = await flows.call(
        w, "POST", "/events/certificate-templates", draft, expected=201
    )
    assert template["signatories"][0]["file_id"] == upload["file_id"]
    assert template["is_legacy"] is False and template["is_active"] is False
    stored = await w["db"].get(
        EventCertificateTemplateVersion, uuid.UUID(template["id"])
    )
    assert stored.signature_blocks[0]["sha256"] == hashlib.sha256(content).hexdigest()
    activated = await flows.call(
        w, "POST", f"/events/certificate-templates/{template['id']}/activate"
    )
    assert activated["is_active"] is True
    listed = await flows.call(w, "GET", "/events/certificate-templates")
    active = {row["kind"] for row in listed if row["is_active"]}
    assert active == {"EVENT", "BADGE"}  # activating one type leaves the other
    legacy = next((row for row in listed if row["is_legacy"]), None)
    if legacy is not None:
        await flows.call(
            w,
            "POST",
            f"/events/certificate-templates/{legacy['id']}/activate",
            expected=422,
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
