"""Who is told about changes to their account, coordinator role and affiliation."""

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.main import app
from app.modules.emails.models import EmailJob
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.emails.services.worker import EmailWorker
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.roles.models import Role
from app.modules.users.models import User, UserStatus
from tests.support import onboarding as flows
from tests.support.email import FakeMail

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


async def delete_account(w, user):
    response = await w["client"].request(
        "DELETE",
        f"/api/v1/users/{user.id}",
        headers=w["headers"]["admin"],
        json={
            "confirmation_email": user.email,
            "reason": "Synthetic private reason",
        },
    )
    assert response.status_code == 204, response.text


async def test_a_deleted_person_gets_one_email_and_nothing_else(mail):
    w = mail
    user = await w["db"].get(User, w["users"]["volunteer"])
    await flows.call(w, "POST", f"/users/{user.id}/deactivate")
    await delete_account(w, user)
    await delete_account(w, user)  # A repeated request changes nothing.
    waiting, job = sorted(
        await account_jobs(w), key=lambda job: job.context["occurred_at"]
    )
    # The older email is cancelled, so they hear only the latest news.
    assert (waiting.context["notice"], waiting.status) == ("DEACTIVATED", "CANCELLED")
    assert job.context["notice"] == "DELETED_BY_ADMIN" and job.priority == 2

    transport = FakeMail()
    await EmailWorker(w["sessions"], w["settings"], transport).tick()
    (message,) = [m for m in transport.messages if m["To"] == user.email]
    assert message["Subject"] == "Your VMIS account was deleted"
    text = message.get_body(preferencelist=("plain",)).get_content()
    assert "An administrator deleted" in text
    assert "Synthetic private reason" not in message.as_string()


async def test_people_who_delete_their_own_account_get_a_confirmation(mail):
    w = mail
    await flows.call(
        w,
        "POST",
        "/me/account/delete",
        {"current_password": "location-test-password-123"},
        as_user="applicant",
    )
    (job,) = await account_jobs(w)
    assert job.context["notice"] == "DELETED_BY_OWNER"
    message = await render(w["db"], job, w["settings"])
    text = message.get_body(preferencelist=("plain",)).get_content()
    assert "If this was not you" in text and "administrator" not in text


async def update_account(w, user, **changes):
    return await flows.call(
        w,
        "PUT",
        f"/users/{user.id}",
        {"email": user.email, "first_name": "Volunteer", "last_name": "T", **changes},
    )


async def test_a_new_role_or_username_is_announced_once(mail):
    w = mail
    user = await w["db"].get(User, w["users"]["applicant"])
    role = Role(code="NOTICE_TEST", name="Records helper", is_active=True)
    w["db"].add(role)
    await w["db"].commit()
    changes = {"role_id": str(role.id), "username": "renamed-person"}
    await update_account(w, user, **changes)
    await update_account(w, user, **changes)

    ((person, body, emailed),) = await notices(w, "ROLE_CHANGED")
    assert person == user.id and emailed and "Records helper" in body
    (job,) = await account_jobs(w)
    assert job.context["notice"] == "USERNAME_CHANGED"
    message = await render(w["db"], job, w["settings"])
    assert "renamed-person" not in message.as_string()


async def test_an_unconfirmed_new_address_is_not_told_about_the_role(mail):
    w = mail
    user = await w["db"].get(User, w["users"]["applicant"])
    role = Role(code="NOTICE_TEST", name="Records helper", is_active=True)
    w["db"].add(role)
    await w["db"].commit()
    await update_account(
        w, user, role_id=str(role.id), email="new-address@example.com", username="other"
    )
    ((_, _, emailed),) = await notices(w, "ROLE_CHANGED")
    assert not emailed
    assert [job.context["notice"] for job in await account_jobs(w)] == [
        "EMAIL_REPLACED"
    ]


async def test_correcting_an_invited_address_sends_a_new_invitation(mail):
    w = mail
    role = await w["db"].scalar(select(Role).where(Role.code == "USER"))
    invited = await flows.call(
        w,
        "POST",
        "/users",
        {
            "email": "mistyped@example.com",
            "first_name": "New",
            "last_name": "Person",
            "role_id": str(role.id),
        },
        expected=201,
    )
    user = await w["db"].get(User, invited["id"])
    assert user.status == UserStatus.PENDING
    await update_account(w, user)
    await update_account(w, user, email="correct@example.com")

    jobs = {
        job.recipient_email: job
        for job in await w["db"].scalars(
            select(EmailJob).where(
                EmailJob.recipient_user_id == user.id,
                EmailJob.template_name == "ACCOUNT_ACTION",
            )
        )
    }
    assert set(jobs) == {"mistyped@example.com", "correct@example.com"}
    message = await render(w["db"], jobs["correct@example.com"], w["settings"])
    assert "/set-password?token=" in message.as_string().replace("=\n", "").replace(
        "=3D", "="
    )
    with pytest.raises(SuppressedEmail):
        await render(w["db"], jobs["mistyped@example.com"], w["settings"])
    assert not await notices(w, "ROLE_CHANGED")


async def test_people_who_never_joined_are_not_told_about_their_account(mail):
    w = mail
    user = await w["db"].get(User, w["users"]["volunteer"])
    user.email_verified_at = user.last_login_at = None
    await w["db"].commit()
    await flows.call(w, "POST", f"/users/{user.id}/deactivate")
    await flows.call(w, "POST", f"/users/{user.id}/activate")
    await delete_account(w, user)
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
    people = [n[0] for n in await notices(w, "COORDINATOR_ASSIGNED")]
    assert sorted(people) == sorted([first, second])

    await flows.call(w, "POST", f"/admin/{rows}/{replacement['id']}/deactivate")
    people = [n[0] for n in await notices(w, "COORDINATOR_ENDED")]
    assert sorted(people) == sorted([first, second])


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
