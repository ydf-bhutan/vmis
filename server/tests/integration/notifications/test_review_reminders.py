"""One reminder per reviewer for submissions that have waited about three days."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.modules.emails.models import EmailJob
from app.modules.emails.services.dispatch import dispatch_batch
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.notifications.services import review_reminders
from app.modules.notifications.services.review_reminders import send_review_reminders
from app.modules.onboarding.models import WorkflowEvent
from app.modules.users.models import User
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def waiting_reviews(w):
    """An affiliation and a consent that both wait for the same coordinator."""
    await w["db"].execute(
        update(User).values(created_at=datetime.now(UTC) - timedelta(days=365))
    )
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    membership = await flows.member(w, org["id"], approve=False)
    await flows.consent(w, org["id"])
    await dispatch_batch(w["db"], w["settings"])
    return membership


async def age(w, days, topic="%"):
    await w["db"].execute(
        update(WorkflowEvent)
        .where(WorkflowEvent.topic.like(topic))
        .values(created_at=datetime.now(UTC) - timedelta(days=days))
    )
    await w["db"].commit()


async def reminders(w, user="applicant"):
    return list(
        await w["db"].scalars(
            select(NotificationMessage)
            .join(
                NotificationReceipt,
                NotificationReceipt.message_id == NotificationMessage.id,
            )
            .where(
                NotificationMessage.type == "REVIEW_REMINDER",
                NotificationReceipt.user_id == w["users"][user],
            )
        )
    )


async def emails(w):
    return list(
        await w["db"].scalars(
            select(EmailJob)
            .where(
                EmailJob.template_name == "REVIEW_REMINDER",
                EmailJob.recipient_user_id == w["users"]["applicant"],
            )
            .execution_options(populate_existing=True)
        )
    )


async def test_one_reminder_covers_everything_and_is_not_repeated(mail):
    w = mail
    await waiting_reviews(w)
    assert await send_review_reminders(w["db"]) == 0, "nothing has waited yet"

    await age(w, 5)
    assert await send_review_reminders(w["db"]) >= 1
    (message,) = await reminders(w)
    assert message.title == "2 items are still waiting for your review"
    assert "1 Organization / Institution affiliation" in message.body
    assert "1 consent submission" in message.body
    assert not await reminders(w, "volunteer")
    (job,) = await emails(w)
    assert len(job.context["event_ids"]) == 2
    email = await render(w["db"], job, w["settings"])
    assert email["Subject"] == message.title
    text = email.get_body(preferencelist=("plain",)).get_content()
    assert "/dashboard/organization-memberships/" in text

    assert await send_review_reminders(w["db"]) == 0
    later = datetime.now(UTC) + timedelta(days=5)
    assert await send_review_reminders(w["db"], current_time=later) == 0
    assert len(await reminders(w)) == len(await emails(w)) == 1


async def test_decided_items_are_left_out(mail):
    w = mail
    membership = await waiting_reviews(w)
    await age(w, 5)
    await send_review_reminders(w["db"])
    (job,) = await emails(w)
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{membership['id']}/approve",
        {"version": membership["version"]},
        as_user="applicant",
    )
    email = await render(w["db"], job, w["settings"])
    assert email["Subject"] == "1 item is still waiting for your review"
    text = email.get_body(preferencelist=("plain",)).get_content()
    assert "/dashboard/organization-memberships/" not in text

    decided = [
        event_id
        for event_id in job.context["event_ids"]
        if (await w["db"].get(WorkflowEvent, event_id)).topic
        == "organization_membership.REVIEW_REQUIRED"
    ]
    job.context = {"event_ids": decided}
    with pytest.raises(SuppressedEmail, match="REVIEW_NO_LONGER_AUTHORIZED"):
        await render(w["db"], job, w["settings"])


async def test_items_decided_before_the_reminder_send_nothing(mail):
    w = mail
    membership = await waiting_reviews(w)
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{membership['id']}/approve",
        {"version": membership["version"]},
        as_user="applicant",
    )
    await age(w, 5, "organization_membership.%")
    assert await send_review_reminders(w["db"]) == 0


async def test_a_newer_request_for_the_same_item_starts_again(mail):
    w = mail
    await waiting_reviews(w)
    topic = "organization_membership.REVIEW_REQUIRED"
    await age(w, 5, topic)
    first = await w["db"].scalar(
        select(WorkflowEvent).where(WorkflowEvent.topic == topic)
    )
    w["db"].add(
        WorkflowEvent(
            topic=topic, payload=dict(first.payload), processed_at=datetime.now(UTC)
        )
    )
    await w["db"].commit()
    assert await send_review_reminders(w["db"]) == 0
    later = datetime.now(UTC) + timedelta(days=5)
    assert await send_review_reminders(w["db"], current_time=later) >= 1


@pytest.mark.parametrize("days,reminded", [(5, True), (40, False)])
async def test_preferences_and_very_old_items(mail, days, reminded):
    w = mail
    await waiting_reviews(w)
    w["db"].add(
        NotificationPreference(
            user_id=w["users"]["applicant"], category="WORKFLOW", email=False
        )
    )
    await age(w, days)
    await send_review_reminders(w["db"])
    assert bool(await reminders(w)) is reminded
    assert not await emails(w)


async def test_reports_without_a_reviewer_wait_for_one(mail, monkeypatch):
    w = mail
    await waiting_reviews(w)
    await age(w, 5)
    unassigned = True

    async def has_no_reviewer(db, event):
        return unassigned

    monkeypatch.setattr(review_reminders, "_has_no_reviewer", has_no_reviewer)
    assert await send_review_reminders(w["db"]) == 0
    unassigned = False
    assert await send_review_reminders(w["db"]) >= 1
