"""Who is told about changes to their account, coordinator role and affiliation."""

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.main import app
from app.modules.emails.models import EmailJob
from app.modules.emails.services.templates import SuppressedEmail, render
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.users.models import User
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def account_jobs(w):
    return list(
        await w["db"].scalars(
            select(EmailJob)
            .where(EmailJob.template_name == "ACCOUNT_NOTICE")
            .order_by(EmailJob.created_at)
        )
    )


async def notices(w, kind):
    """(recipient, body, has email) for each notice of this type."""
    rows = await w["db"].execute(
        select(
            NotificationReceipt.user_id,
            NotificationMessage.body,
            NotificationReceipt.email_job_id,
        )
        .join(
            NotificationMessage,
            NotificationMessage.id == NotificationReceipt.message_id,
        )
        .where(NotificationMessage.type == kind, NotificationReceipt.in_app.is_(True))
        .order_by(NotificationMessage.created_at)
    )
    return [(user_id, body, job is not None) for user_id, body, job in rows]


async def change_email(w, email):
    await flows.call(
        w,
        "PUT",
        f"/users/{w['users']['volunteer']}",
        {"email": email, "first_name": "Volunteer", "last_name": "Test"},
    )


async def test_the_replaced_address_is_told_once(mail):
    w = mail
    user = await w["db"].get(User, w["users"]["volunteer"])
    old = user.email
    await change_email(w, old)
    assert not await account_jobs(w), "saving the same address changes nothing"

    await change_email(w, "someone-new@example.com")
    (job,) = await account_jobs(w)
    assert (job.recipient_email, job.priority) == (old, 2)
    message = await render(w["db"], job, w["settings"])
    assert message["To"] == old
    assert "someone-new" not in message.as_string()

    # Nobody confirmed the new address, so it may belong to a stranger.
    await change_email(w, "corrected@example.com")
    assert len(await account_jobs(w)) == 1

    await change_email(w, old)
    with pytest.raises(SuppressedEmail, match="RECIPIENT_CHANGED"):
        await render(w["db"], job, w["settings"])


async def test_deactivated_and_reactivated_accounts_are_told(mail):
    w = mail
    path = f"/users/{w['users']['volunteer']}"
    await flows.call(w, "POST", f"{path}/deactivate")
    await flows.call(w, "POST", f"{path}/deactivate")
    (off,) = await account_jobs(w)
    assert off.context["notice"] == "DEACTIVATED"
    message = await render(w["db"], off, w["settings"])
    assert message["Subject"] == "Your VMIS account was deactivated"

    await flows.call(w, "POST", f"{path}/activate")
    _, on = await account_jobs(w)
    message = await render(w["db"], on, w["settings"])
    assert message["Subject"] == "Your VMIS account is active again"
    with pytest.raises(SuppressedEmail, match="RECIPIENT_CHANGED"):
        await render(w["db"], off, w["settings"])


async def test_people_who_never_joined_are_not_told_about_their_account(mail):
    w = mail
    user = await w["db"].get(User, w["users"]["volunteer"])
    user.email_verified_at = user.last_login_at = None
    await w["db"].commit()
    await flows.call(w, "POST", f"/users/{user.id}/deactivate")
    await flows.call(w, "POST", f"/users/{user.id}/activate")
    assert not await account_jobs(w)


@pytest.mark.parametrize("area", [False, True])
async def test_direct_coordinator_changes_reach_everyone_affected(mail, area):
    w = mail
    api_settings = app.dependency_overrides[get_settings]()
    api_settings.onboarding_allow_manual_coordinator_assignment = True
    first, second = w["users"]["applicant"], w["users"]["other_applicant"]
    if area:
        target, name = f"administrative-areas/{w['area']}", "Thimphu"
        rows = "administrative-area-coordinator-assignments"
    else:
        org = await flows.organization(w)
        target, name = f"organizations/{org['id']}", org["name"]
        rows = "organization-coordinator-assignments"
    # These are about access, so turning off other notices does not hide them.
    w["db"].add(
        NotificationPreference(
            user_id=first, category="WORKFLOW", in_app=False, email=False
        )
    )
    await w["db"].commit()
    row = await flows.call(
        w, "POST", f"/admin/{target}/coordinators/{first}/assign", {}
    )
    ((person, body, emailed),) = await notices(w, "COORDINATOR_ASSIGNED")
    assert person == first and emailed and name in body

    replacement = await flows.call(
        w, "POST", f"/admin/{rows}/{row['id']}/replace", {"user_id": str(second)}
    )
    ((person, body, emailed),) = await notices(w, "COORDINATOR_ENDED")
    assert person == first and emailed and name in body
    assert [n[0] for n in await notices(w, "COORDINATOR_ASSIGNED")] == [first, second]

    await flows.call(w, "POST", f"/admin/{rows}/{replacement['id']}/deactivate")
    assert [n[0] for n in await notices(w, "COORDINATOR_ENDED")] == [first, second]


async def test_approved_applications_do_not_repeat_the_news(mail):
    w = mail
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    assert not await notices(w, "COORDINATOR_ASSIGNED")


async def test_removed_members_are_told_without_the_private_reason(mail):
    w = mail
    org = await flows.organization(w)
    member = await flows.member(w, org["id"])
    path = f"/coordinator/organization-memberships/{member['id']}"
    detail = await flows.call(w, "GET", path)
    await flows.call(
        w,
        "POST",
        f"{path}/remove",
        {"version": detail["version"], "comment": "Synthetic private reason"},
    )
    ((person, body, emailed),) = await notices(w, "MEMBERSHIP_REMOVED")
    assert person == w["users"]["volunteer"] and emailed
    assert body == f"You are no longer a member of {org['name']}."
    job = await w["db"].scalar(
        select(EmailJob)
        .join(NotificationReceipt, NotificationReceipt.email_job_id == EmailJob.id)
        .join(
            NotificationMessage,
            NotificationMessage.id == NotificationReceipt.message_id,
        )
        .where(NotificationMessage.type == "MEMBERSHIP_REMOVED")
    )
    message = await render(w["db"], job, w["settings"])
    assert "Synthetic private reason" not in message.as_string()
