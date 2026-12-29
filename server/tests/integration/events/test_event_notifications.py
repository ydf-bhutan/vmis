"""The right people hear about event submissions, edits and rejected changes."""

import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest_asyncio
from sqlalchemy import select

from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment
from app.modules.emails.models import EmailJob
from app.modules.emails.services.templates import SuppressedEmail, render
from app.modules.event_types.models import EventType
from app.modules.events.models import (
    Event,
    EventDzongkhag,
    EventRegistration,
    EventReport,
)
from app.modules.events.services.events import notify_report_reviewers
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.notifications.services.dispatch import dispatch_batch
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserStatus
from app.seeders.seed_bhutan_locations import seed as seed_geography
from tests.support import onboarding as flows
from tests.support.email import config

pytestmark = flows.pytestmark
SETTINGS = config(email_from_address="sender@example.com")
COORDINATOR = "other_applicant"


@pytest_asyncio.fixture
async def w(files_api, monkeypatch):
    await seed_geography(files_api[1])
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        db = workflow["db"]
        kind = EventType(name=f"Community activity {uuid.uuid4()}", is_active=True)
        db.add(kind)
        role = await db.scalar(select(Role).where(Role.code == "DZONGKHAG_COORDINATOR"))
        await assign_account_role(db, workflow["users"][COORDINATOR], role)
        db.add(
            AdministrativeAreaCoordinatorAssignment(
                user_id=workflow["users"][COORDINATOR],
                administrative_area_id=uuid.UUID(workflow["area"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=workflow["users"]["admin"],
                source="ADMIN_MANUAL",
            )
        )
        await db.commit()
        workflow["event_type"] = str(kind.id)
        yield workflow


def details(w, **changes):
    now = datetime.now(ZoneInfo("Asia/Thimphu")).replace(microsecond=0)
    day = now + timedelta(days=3)
    return {
        "title": "River clean-up",
        "event_type_id": w["event_type"],
        "description": "<p>Clean the river bank.</p>",
        "start_at": day.replace(hour=12).isoformat(),
        "end_at": day.replace(hour=14).isoformat(),
        "registration_closes_at": (now + timedelta(days=1)).isoformat(),
        "participation_format": "IN_PERSON",
        "venue_name": "<p>Town hall</p>",
        "capacity": 25,
        "service_hours": 2,
        "timezone_name": "Asia/Thimphu",
        **changes,
    }


async def submit(w, body, as_user):
    draft = await flows.call(w, "POST", "/events", body, expected=201, as_user=as_user)
    return await flows.call(
        w, "POST", f"/events/{draft['id']}/publish", as_user=as_user
    )


async def notices(w, kind):
    """(recipient, body, was an email queued) for each notification of this type."""
    rows = await w["db"].execute(
        select(
            NotificationReceipt.user_id,
            NotificationMessage.body,
            NotificationReceipt.email_job_id,
        )
        .join(NotificationMessage)
        .where(NotificationMessage.type == kind)
        .order_by(NotificationMessage.created_at)
        .execution_options(populate_existing=True)
    )
    return [(user, body, job is not None) for user, body, job in rows]


async def test_approvers_get_one_grouped_email_for_new_events(w):
    first = await submit(w, details(w), COORDINATOR)
    assert first["status"] == "PENDING_APPROVAL"
    later = datetime.now(ZoneInfo("Asia/Thimphu")).replace(microsecond=0)
    later += timedelta(days=5)
    second = await submit(
        w,
        details(
            w,
            title="Tree planting",
            start_at=later.replace(hour=12).isoformat(),
            end_at=later.replace(hour=14).isoformat(),
        ),
        COORDINATOR,
    )
    await dispatch_batch(w["db"], w["settings"])
    asked = await notices(w, "event_submission.REVIEW_REQUIRED")
    assert (
        w["users"]["admin"],
        (
            f'{COORDINATOR} Test submitted the event "River clean-up" for approval. '
            "Open it to review the details."
        ),
        False,
    ) in asked
    assert w["users"][COORDINATOR] not in {user for user, _, _ in asked}
    [job] = await w["db"].scalars(
        select(EmailJob).where(
            EmailJob.template_name == "REVIEW_DIGEST",
            EmailJob.recipient_user_id == w["users"]["admin"],
        )
    )
    message = await render(w["db"], job, SETTINGS)
    assert message["Subject"] == "You have 2 items to review"

    # Decided events leave the waiting email, and an empty email is not sent.
    await flows.call(
        w, "POST", f"/events/{first['id']}/review", {"decision": "APPROVE"}
    )
    message = await render(w["db"], job, SETTINGS)
    assert message["Subject"] == "An event needs your review"
    text = message.get_body(preferencelist=("plain",)).get_content()
    assert f"/dashboard/events/{second['id']}" in text
    await flows.call(w, "POST", f"/events/{second['id']}/cancel", {"reason": "Rain"})
    try:
        await render(w["db"], job, SETTINGS)
    except SuppressedEmail:
        pass
    else:
        raise AssertionError("an email with nothing left to review was rendered")


async def test_volunteers_hear_about_edits_that_matter(w):
    body = details(w)
    event = await submit(w, body, "admin")
    assert event["status"] == "OPEN"
    path = f"/events/{event['id']}"
    w["db"].add(
        EventRegistration(
            event_id=uuid.UUID(event["id"]), volunteer_user_id=w["users"]["volunteer"]
        )
    )
    await w["db"].commit()

    # Saving without a change, or changing only the capacity, tells nobody.
    await flows.call(w, "PUT", path, body)
    body["capacity"] = 30
    await flows.call(w, "PUT", path, body)
    assert await notices(w, "EVENT_DETAILS_UPDATED") == []

    # Dates and places stay locked once someone has registered.
    await flows.call(
        w, "PUT", path, {**body, "venue_name": "<p>Library</p>"}, expected=409
    )
    assert await notices(w, "EVENT_DETAILS_UPDATED") == []

    body["description"] = "<p>Bring gloves and water.</p>"
    await flows.call(w, "PUT", path, body)
    volunteer = w["users"]["volunteer"]
    assert await notices(w, "EVENT_DETAILS_UPDATED") == [
        (
            volunteer,
            (
                'The details of "River clean-up" were updated. Changed: description. '
                "Review the updated event details."
            ),
            False,
        )
    ]
    body["title"] = "Riverside clean-up " + "x" * 230
    await flows.call(w, "PUT", path, body)
    [_, (user, text, emailed)] = await notices(w, "EVENT_DETAILS_UPDATED")
    assert user == volunteer and emailed
    assert text.startswith('"River clean-up" is now called "Riverside clean-up ')
    [job] = await w["db"].scalars(
        select(EmailJob).where(
            EmailJob.recipient_user_id == volunteer,
            EmailJob.template_name == "NOTIFICATION",
        )
    )
    message = await render(w["db"], job, SETTINGS)
    assert (
        "Place: Town hall" in message.get_body(preferencelist=("plain",)).get_content()
    )


async def test_rejected_changes_are_explained_to_the_person_who_proposed_them(w):
    body = details(w)
    event = await submit(w, body, COORDINATOR)
    path = f"/events/{event['id']}"
    await flows.call(w, "POST", f"{path}/review", {"decision": "APPROVE"})
    await flows.call(w, "PUT", path, {**body, "capacity": 40}, as_user=COORDINATOR)
    change = await flows.call(w, "GET", f"{path}/change-request")
    await flows.call(
        w,
        "POST",
        f"{path}/change-request/review",
        {
            "request_id": change["request_id"],
            "decision": "REJECT",
            "comment": "The hall is too small.",
        },
    )
    assert await notices(w, "EVENT_CHANGE_REJECTED") == [
        (
            w["users"][COORDINATOR],
            (
                'YDF did not approve your proposed changes to "River clean-up". '
                "Reviewer comment: The hall is too small."
            ),
            True,
        )
    ]


async def test_approved_changes_are_confirmed_to_the_person_who_proposed_them(w):
    body = details(w)
    event = await submit(w, body, COORDINATOR)
    path = f"/events/{event['id']}"
    await flows.call(w, "POST", f"{path}/review", {"decision": "APPROVE"})
    await flows.call(w, "PUT", path, {**body, "capacity": 40}, as_user=COORDINATOR)
    change = await flows.call(w, "GET", f"{path}/change-request")
    await flows.call(
        w,
        "POST",
        f"{path}/change-request/review",
        {"request_id": change["request_id"], "decision": "APPROVE"},
    )
    [(user, text, emailed)] = await notices(w, "EVENT_CHANGE_APPROVED")
    assert user == w["users"][COORDINATOR] and not emailed
    assert text.startswith('YDF approved your proposed changes to "River clean-up".')


async def test_a_dzongkhag_wide_event_can_be_saved_again_as_the_form_sends_it(w):
    draft = await flows.call(
        w, "POST", "/events", details(w), expected=201, as_user=COORDINATOR
    )
    assert [area["id"] for area in draft["audience_dzongkhags"]] == [w["area"]]
    path, scope = f"/events/{draft['id']}", {"visibility_scope": "RESTRICTED"}
    saved = await flows.call(
        w,
        "PUT",
        path,
        details(w, **scope, dzongkhag_ids=[w["area"]]),
        as_user=COORDINATOR,
    )
    assert [area["id"] for area in saved["audience_dzongkhags"]] == [w["area"]]
    # Anything outside the coordinator's own area is still refused.
    for outside in (
        {"dzongkhag_ids": [str(uuid.uuid4())]},
        {"dzongkhag_ids": [w["area"]], "organization_ids": [str(uuid.uuid4())]},
    ):
        await flows.call(
            w,
            "PUT",
            path,
            details(w, **scope, **outside),
            expected=422,
            as_user=COORDINATOR,
        )


async def test_an_event_with_more_than_500_volunteers_can_be_cancelled(w):
    event = await submit(w, details(w, capacity=600), "admin")
    people = [
        User(
            id=uuid.uuid4(),
            email=f"crowd-{n}@workflow.example.com",
            username=f"crowd-{n}",
            password_hash="synthetic",
            status=UserStatus.ACTIVE,
        )
        for n in range(501)
    ]
    w["db"].add_all(people)
    await w["db"].flush()
    w["db"].add_all(
        EventRegistration(event_id=uuid.UUID(event["id"]), volunteer_user_id=person.id)
        for person in people
    )
    await w["db"].commit()
    await flows.call(w, "POST", f"/events/{event['id']}/cancel", {"reason": "Rain"})
    told = await notices(w, "EVENT_CANCELLED")
    assert {user for user, _, _ in told} == {person.id for person in people}
    assert len(told) == 501 and all(emailed for _, _, emailed in told)


async def test_pasted_line_breaks_in_an_event_name_do_not_break_its_emails(w):
    event = await submit(w, details(w, title="River\tclean-up\n day"), "admin")
    assert event["title"] == "River clean-up day"
    await flows.call(
        w, "POST", "/events", details(w, title="\t\n"), expected=422, as_user="admin"
    )
    # Names saved before this rule may still hold them.
    row = await w["db"].get(Event, uuid.UUID(event["id"]))
    row.title = "River\tclean-up\u2028day"
    w["db"].add(
        EventRegistration(event_id=row.id, volunteer_user_id=w["users"]["volunteer"])
    )
    await w["db"].commit()
    await flows.call(w, "POST", f"/events/{event['id']}/cancel", {"reason": "Rain"})
    [job] = await w["db"].scalars(
        select(EmailJob).where(
            EmailJob.recipient_user_id == w["users"]["volunteer"],
            EmailJob.template_name == "NOTIFICATION",
        )
    )
    message = await render(w["db"], job, SETTINGS)
    assert message["Subject"] == "Event cancelled: River clean-up day"


async def test_admins_hear_about_reports_no_dzongkhag_coordinator_can_review(w):
    db = w["db"]
    event = await submit(w, details(w), "admin")
    report = EventReport(
        event_id=uuid.UUID(event["id"]),
        submitted_by_user_id=w["users"]["volunteer"],
        event_summary="Cleaned the river.",
        results_challenges="None.",
        status="SUBMITTED",
        workflow_stage="DZONGKHAG_REVIEW",
        submitted_at=datetime.now(UTC),
    )
    db.add(report)
    await db.flush()
    await notify_report_reviewers(db, report, event["title"], "submit")
    told = await notices(w, "EVENT_REPORT_SUBMIT")
    # The workflow fixture also has a seeded admin.
    assert w["users"]["admin"] in {user for user, _, _ in told}
    assert not {w["users"][COORDINATOR], w["users"]["volunteer"]} & {
        user for user, _, _ in told
    }
    assert all(
        "No active Dzongkhag coordinator can review it." in text for _, text, _ in told
    )

    db.add(EventDzongkhag(event_id=report.event_id, dzongkhag_id=uuid.UUID(w["area"])))
    await db.flush()
    await notify_report_reviewers(db, report, event["title"], "resubmit")
    [(user, text, _)] = await notices(w, "EVENT_REPORT_RESUBMIT")
    assert user == w["users"][COORDINATOR]
    assert text == "River clean-up: The revised report is ready for review."
