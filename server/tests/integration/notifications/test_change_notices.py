"""People hear about decisions and changes that used to be silent."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from sqlalchemy import select

from app.modules.emails.models import EmailJob
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventRegistration
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.notifications.services.dispatch import dispatch_batch
from app.modules.organizations.models import OrganizationMembership
from app.modules.reports.models import ProgrammeReport
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourAction,
    ServiceHourRecord,
)
from app.modules.service_hours.services.removed_hours import tell_removed_hours
from app.modules.users.models import User, UserStatus
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def notices(w, kind):
    """(recipient, body, path, was an email queued) for each notice of this type."""
    rows = await w["db"].execute(
        select(
            NotificationReceipt.user_id,
            NotificationMessage.body,
            NotificationMessage.action_path,
            NotificationReceipt.email_job_id,
        )
        .join(NotificationMessage)
        .where(NotificationMessage.type == kind)
        .execution_options(populate_existing=True)
    )
    return [(user, body, path, job is not None) for user, body, path, job in rows]


async def told(w, kind):
    return [row[0] for row in await notices(w, kind)]


async def unread(w, kind):
    return set(
        await w["db"].scalars(
            select(NotificationReceipt.user_id)
            .join(NotificationMessage)
            .where(
                NotificationMessage.type == kind, NotificationReceipt.read_at.is_(None)
            )
        )
    )


async def review_emails(w, user_id):
    return list(
        await w["db"].scalars(
            select(EmailJob).where(
                EmailJob.recipient_user_id == user_id,
                EmailJob.template_name == "REVIEW_DIGEST",
            )
        )
    )


async def still_sent(w, job):
    try:
        return await render(w["db"], job, w["settings"])
    except SuppressedEmail:
        return None


# Testimonials


async def submit_story(w, title="Working together"):
    return await flows.call(
        w,
        "POST",
        "/testimonials",
        {
            "title": title,
            "experience_description": "I helped my community.",
            "lessons_learned": "Teamwork matters.",
        },
        as_user="volunteer",
        expected=201,
    )


async def test_testimonials_are_reviewed_together_and_answered(mail):
    w = mail
    admin, author = w["users"]["admin"], w["users"]["volunteer"]
    first, second = await submit_story(w), await submit_story(w, "Another day")
    await dispatch_batch(w["db"], w["settings"])
    assert admin in await unread(w, "testimonial.REVIEW_REQUIRED")
    assert author not in await told(w, "testimonial.REVIEW_REQUIRED")
    (job,) = await review_emails(w, admin)
    assert len(job.context["event_ids"]) == 2, "both stories share one email"
    message = await still_sent(w, job)
    assert message["Subject"] == "You have 2 items to review"

    await flows.call(w, "POST", f"/admin/testimonials/{first['id']}/publish")
    ((person, _, path, emailed),) = await notices(w, "TESTIMONIAL_PUBLISHED")
    assert person == author and emailed
    assert path == f"/dashboard/testimonials/mine/{first['id']}"
    message = await still_sent(w, job)
    assert "Another day" not in message.as_string()
    assert message["Subject"] == "A testimonial needs your review"

    await flows.call(w, "POST", f"/admin/testimonials/{second['id']}/reject")
    assert await told(w, "TESTIMONIAL_REJECTED") == [author]
    assert await still_sent(w, job) is None
    assert not await unread(w, "testimonial.REVIEW_REQUIRED")

    await flows.call(w, "POST", f"/admin/testimonials/{first['id']}/unpublish")
    await flows.call(w, "POST", f"/admin/testimonials/{first['id']}/publish")
    assert await told(w, "TESTIMONIAL_UNPUBLISHED") == [author]
    assert await told(w, "TESTIMONIAL_PUBLISHED") == [author, author]


async def test_withdrawn_testimonials_leave_the_review_list(mail):
    w = mail
    story = await submit_story(w)
    await dispatch_batch(w["db"], w["settings"])
    await flows.call(
        w, "POST", f"/testimonials/{story['id']}/withdraw", as_user="volunteer"
    )
    assert not await unread(w, "testimonial.REVIEW_REQUIRED")
    (job,) = await review_emails(w, w["users"]["admin"])
    assert await still_sent(w, job) is None


# Event teams and hours


@pytest_asyncio.fixture
async def event(mail):
    """A finished event run by the admin, with one coordinator helping."""
    w, db = mail, mail["db"]
    kind = EventType(name=f"Community activity {uuid.uuid4()}", is_active=True)
    db.add(kind)
    role = await db.scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    await assign_account_role(db, w["users"]["applicant"], role)
    await db.flush()
    ended = datetime.now(UTC) - timedelta(hours=2)
    row = Event(
        title="River clean-up",
        event_type_id=kind.id,
        created_by_user_id=w["users"]["admin"],
        start_at=ended - timedelta(hours=2),
        end_at=ended,
        registration_closes_at=ended - timedelta(hours=3),
        venue_name="Town hall",
        capacity=10,
        service_hours=2,
        status="COMPLETED",
        published_at=ended - timedelta(days=1),
        completed_at=ended,
    )
    db.add(row)
    await db.flush()
    db.add(
        CoordinatorServiceContribution(event_id=row.id, user_id=w["users"]["applicant"])
    )
    await db.commit()
    return row


async def submit_hours(w, event, version):
    return await flows.call(
        w,
        "PUT",
        f"/me/service-hours/contributions/{event.id}",
        {
            "version": version,
            "description": "Set up the site",
            "intervals": [
                {"start": event.start_at.isoformat(), "end": event.end_at.isoformat()}
            ],
        },
        as_user="applicant",
    )


async def decide_hours(w, event, version, decision, feedback=""):
    return await flows.call(
        w,
        "PATCH",
        f"/events/{event.id}/coordinator-contributions/{w['users']['applicant']}",
        {"version": version, "decision": decision, "feedback": feedback},
    )


async def test_coordinator_hours_reach_the_organizer_and_come_back(mail, event):
    w, helper = mail, mail["users"]["applicant"]
    await submit_hours(w, event, 1)
    ((person, body, path, emailed),) = await notices(w, "CONTRIBUTION_SUBMITTED")
    assert person == w["users"]["admin"] and not emailed
    assert "River clean-up" in body and path == f"/dashboard/events/{event.id}"

    for _ in range(2):  # A repeated request is not announced twice.
        await decide_hours(w, event, 2, "CHANGES_REQUESTED", "Synthetic feedback")
    ((person, body, _, emailed),) = await notices(w, "CONTRIBUTION_CHANGES_REQUESTED")
    assert person == helper and emailed and "Synthetic feedback" not in body

    await submit_hours(w, event, 3)
    await decide_hours(w, event, 4, "VERIFIED")
    ((person, _, _, emailed),) = await notices(w, "CONTRIBUTION_VERIFIED")
    assert person == helper and not emailed


async def test_admins_review_hours_when_the_organizer_is_the_contributor(mail, event):
    w = mail
    event.created_by_user_id = w["users"]["applicant"]
    await w["db"].commit()
    await submit_hours(w, event, 1)
    people = await told(w, "CONTRIBUTION_SUBMITTED")
    assert w["users"]["admin"] in people and w["users"]["applicant"] not in people


async def test_a_removed_event_manager_is_told(mail, event):
    w = mail
    record = await w["db"].scalar(select(CoordinatorServiceContribution))
    record.manages_event = True
    await w["db"].commit()
    for _ in range(2):
        await flows.call(
            w,
            "POST",
            f"/events/{event.id}/coordinator-contributions",
            {"user_id": str(record.user_id), "manages_event": False},
        )
    ((person, body, _, emailed),) = await notices(w, "EVENT_TEAM_REMOVED")
    assert person == record.user_id and not emailed and "River clean-up" in body


async def test_the_team_hears_about_a_cancelled_event(mail, event):
    w, db = mail, mail["db"]
    organizer, manager = w["users"]["other_applicant"], w["users"]["applicant"]
    event.created_by_user_id = organizer
    event.status, event.completed_at = "OPEN", None
    event.start_at = datetime.now(UTC) + timedelta(days=2)
    event.end_at = event.start_at + timedelta(hours=2)
    record = await db.scalar(select(CoordinatorServiceContribution))
    record.manages_event = True
    helper = CoordinatorServiceContribution(
        event_id=event.id, user_id=w["users"]["other_volunteer"]
    )
    db.add_all(
        [
            helper,
            EventRegistration(
                event_id=event.id, volunteer_user_id=w["users"]["volunteer"]
            ),
        ]
    )
    await db.commit()
    await flows.call(w, "POST", f"/events/{event.id}/cancel", {"reason": "Heavy rain"})
    team = await notices(w, "EVENT_TEAM_CANCELLED")
    assert {row[0] for row in team} == {organizer, manager}
    assert all(emailed and "Heavy rain" in body for _, body, _, emailed in team)
    assert await told(w, "EVENT_CANCELLED") == [w["users"]["volunteer"]]


async def test_removed_hours_are_reported_once_the_correction_stands(mail, event):
    w, db = mail, mail["db"]
    current = datetime.now(UTC)

    async def record(user, *history):
        registration = EventRegistration(
            event_id=event.id, volunteer_user_id=w["users"][user]
        )
        db.add(registration)
        await db.flush()
        row = ServiceHourRecord(
            registration_id=registration.id,
            event_id=event.id,
            volunteer_user_id=registration.volunteer_user_id,
            hours=2,
            source="EVENT_CREDIT",
            status=history[-1][0],
            reviewed_at=current,
        )
        db.add(row)
        await db.flush()
        db.add_all(
            ServiceHourAction(
                service_hour_record_id=row.id,
                action=action,
                hours=2,
                created_at=current - timedelta(minutes=minutes),
            )
            for action, minutes in history
        )

    await record("volunteer", ("VERIFIED", 300), ("REJECTED", 90))
    await record("other_volunteer", ("VERIFIED", 300), ("REJECTED", 10))
    # Given back again, and never credited in the first place.
    await record("applicant", ("VERIFIED", 300), ("REJECTED", 90), ("VERIFIED", 80))
    await record("other_applicant", ("SUBMITTED", 300), ("REJECTED", 90))
    await db.commit()
    assert await tell_removed_hours(db) == 1
    assert await tell_removed_hours(db) == 0
    ((person, body, _, emailed),) = await notices(w, "SERVICE_HOURS_REMOVED")
    assert person == w["users"]["volunteer"] and "River clean-up" in body
    assert not emailed


# Programme reports


async def submit_report(w, scope_id, *, kind="YVIA_PROGRESS", author="applicant"):
    return await flows.call(
        w,
        "POST",
        "/programme-reports",
        {
            "kind": kind,
            "scope_id": scope_id,
            "title": "January progress",
            "date_from": "2026-01-01",
            "date_to": "2026-01-31",
            "file_id": await flows.ready_document(w, author, "PROGRAMME_REPORT_PDF"),
            "source_ids": [],
        },
        as_user=author,
        expected=201,
    )


async def test_programme_reports_are_announced_at_each_step(mail):
    w = mail
    author, district = w["users"]["applicant"], w["users"]["other_applicant"]
    school = await flows.organization(w)
    await flows.approve_coordinator(w, school["id"])
    await flows.approve_coordinator(w, as_user="other_applicant", area=True)
    report = await submit_report(w, school["id"])
    assert report["status"] == "WITH_DZONGKHAG"
    await dispatch_batch(w["db"], w["settings"])
    ((person, _, path, _),) = await notices(w, "programme_report.REVIEW_REQUIRED")
    assert person == district
    assert path == "/dashboard/reports/documents?view=district"
    assert not await told(w, "PROGRAMME_REPORT_RECEIVED")
    (job,) = await review_emails(w, district)
    assert await still_sent(w, job)

    response = await w["client"].post(
        f"/api/v1/programme-reports/{report['id']}/forward",
        headers=w["headers"]["other_applicant"],
    )
    assert response.status_code == 204, response.text
    assert await still_sent(w, job) is None
    assert not await unread(w, "programme_report.REVIEW_REQUIRED")
    assert await told(w, "PROGRAMME_REPORT_FORWARDED") == [author]
    received = await notices(w, "PROGRAMME_REPORT_RECEIVED")
    people = {row[0] for row in received}
    assert w["users"]["admin"] in people and not {author, district} & people
    assert not any(emailed for *_, emailed in received)


async def test_admins_hear_when_nobody_can_forward_a_report(mail):
    w = mail
    school = await flows.organization(w)
    await flows.approve_coordinator(w, school["id"])
    await submit_report(w, school["id"])
    await dispatch_batch(w["db"], w["settings"])
    rows = await notices(w, "programme_report.REVIEW_REQUIRED")
    assert w["users"]["admin"] in {row[0] for row in rows}
    assert w["users"]["applicant"] not in {row[0] for row in rows}
    assert {row[2] for row in rows} == {"/dashboard/coordinators"}
    assert "no active coordinator" in rows[0][1]
    assert not await review_emails(w, w["users"]["admin"])
    assert (await w["db"].scalar(select(ProgrammeReport))).status == "WITH_DZONGKHAG"


# Organizations / Institutions


async def test_suspension_reaches_the_coordinator_and_every_member(mail):
    w, db = mail, mail["db"]
    school = await flows.organization(w)
    await flows.approve_coordinator(w, school["id"])
    await flows.member(w, school["id"])
    crowd = [
        User(
            id=uuid.uuid4(),
            email=f"crowd-{n}@workflow.example.com",
            username=f"crowd-{n}",
            password_hash="synthetic",
            status=UserStatus.ACTIVE,
        )
        for n in range(501)
    ]
    db.add_all(crowd)
    await db.flush()
    db.add_all(
        OrganizationMembership(
            user_id=person.id,
            organization_id=uuid.UUID(school["id"]),
            membership_type="MEMBER",
            status="ACTIVE",
        )
        for person in crowd
    )
    await db.commit()
    path = f"/admin/organizations/{school['id']}"
    await flows.call(w, "POST", f"{path}/suspend")
    await flows.call(w, "POST", f"{path}/suspend")  # Already suspended.
    ((person, _, _, emailed),) = await notices(w, "ORGANIZATION_STATUS_COORDINATOR")
    assert person == w["users"]["applicant"] and emailed
    members = await notices(w, "ORGANIZATION_STATUS")
    assert len(members) == 502 and not any(emailed for *_, emailed in members)
    assert {row[0] for row in members} == {
        w["users"]["volunteer"],
        *(person.id for person in crowd),
    }

    await flows.call(w, "POST", f"{path}/activate")
    assert len(await notices(w, "ORGANIZATION_STATUS_COORDINATOR")) == 2
