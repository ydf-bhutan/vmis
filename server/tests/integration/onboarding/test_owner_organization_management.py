"""Owner organization management retains review feedback and isolates histories."""

import uuid

from sqlalchemy import delete, select

from app.modules.notifications.models import NotificationMessage
from app.modules.notifications.services.dispatch import dispatch_event
from app.modules.onboarding.models import WorkflowEvent
from app.modules.organizations.models import OrganizationMembership
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_read_only_owners_can_follow_status_but_cannot_change_affiliations_or_requests(
    workflow,
):
    w = workflow
    org = await flows.organization(w)
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": org["id"]},
        as_user="applicant",
    )
    membership = (
        await flows.call(w, "GET", "/me/organization-memberships", as_user="applicant")
    )[0]
    role = await w["db"].scalar(select(Role.id).where(Role.code == "APPLICANT"))
    permission = await w["db"].scalar(
        select(Permission.id).where(Permission.code == "profile.update")
    )
    await w["db"].execute(
        delete(RolePermission).where(
            RolePermission.role_id == role, RolePermission.permission_id == permission
        )
    )
    await w["db"].flush()
    assert (
        len(
            await flows.call(
                w, "GET", "/me/organization-memberships", as_user="applicant"
            )
        )
        == 1
    )
    await flows.call(
        w,
        "POST",
        f"/me/organization-memberships/{membership['id']}/leave",
        as_user="applicant",
        expected=403,
    )
    await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "registration_status": "NOT_REGISTERED",
            "organization_name": "Read-only proposal",
            "organization_type_id": w["type"],
            "location_id": w["area"],
        },
        as_user="applicant",
        expected=403,
    )


async def test_reviewer_feedback_is_retained_for_the_owner_and_not_other_users(
    workflow,
):
    w = workflow
    org = await flows.organization(w)
    row = await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": org["id"]},
        as_user="applicant",
    )
    assert row["membership"]["status"] == "PENDING"
    members = await flows.call(
        w, "GET", "/me/organization-memberships?current=true", as_user="applicant"
    )
    membership = members[0]
    assert membership["organization_name"] == org["name"]
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{membership['id']}/reject",
        {
            "version": membership["version"],
            "comment": "Please confirm your enrollment with the institution.",
        },
    )
    current = await flows.call(
        w, "GET", "/me/organization-memberships?current=true", as_user="applicant"
    )
    assert current[0]["status"] == "REJECTED"
    history = await flows.call(
        w, "GET", "/me/organization-memberships?current=true", as_user="applicant"
    )
    assert (
        history[0]["review_comment"]
        == "Please confirm your enrollment with the institution."
    )
    assert history[0]["reviewed_at"] is not None
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "organization_membership.REJECTED",
            WorkflowEvent.recipient_user_id == w["users"]["applicant"],
        )
    )
    await dispatch_event(w["db"], event, w["settings"])
    message = await w["db"].scalar(
        select(NotificationMessage).where(
            NotificationMessage.type == "organization_membership.REJECTED"
        )
    )
    assert message.action_path == "/dashboard/my-organizations"
    assert (
        await flows.call(
            w, "GET", "/me/organization-memberships", as_user="other_applicant"
        )
        == []
    )


async def test_pending_affiliation_does_not_replace_active_primary_and_owner_can_leave(
    workflow,
):
    w = workflow
    first = await flows.organization(w, "First institution")
    second = await flows.organization(w, "Second institution")
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": first["id"]},
        as_user="applicant",
    )
    row = (
        await flows.call(w, "GET", "/me/organization-memberships", as_user="applicant")
    )[0]
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{row['id']}/approve",
        {"version": row["version"]},
    )
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": second["id"]},
        as_user="applicant",
    )
    current = await flows.call(
        w, "GET", "/me/organization-memberships?current=true", as_user="applicant"
    )
    assert current[0]["id"] == row["id"] and current[0]["is_primary"]
    pending = next(item for item in current if item["status"] == "PENDING")
    await flows.call(
        w,
        "POST",
        f"/me/organization-memberships/{pending['id']}/leave",
        as_user="other_applicant",
        expected=404,
    )
    await flows.call(
        w,
        "POST",
        f"/me/organization-memberships/{pending['id']}/make-primary",
        as_user="applicant",
        expected=409,
    )
    await flows.call(
        w,
        "POST",
        f"/me/organization-memberships/{pending['id']}/leave",
        as_user="applicant",
    )
    await flows.call(
        w,
        "POST",
        f"/me/organization-memberships/{row['id']}/leave",
        as_user="applicant",
    )
    current = await flows.call(
        w, "GET", "/me/organization-memberships?current=true", as_user="applicant"
    )
    assert current == []
    history = await flows.call(
        w, "GET", "/me/organization-memberships?current=false", as_user="applicant"
    )
    assert len(history) == 2 and all(
        item["status"] == "LEFT" and not item["is_primary"] for item in history
    )
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": first["id"]},
        as_user="applicant",
    )
    assert (
        len(
            await flows.call(
                w,
                "GET",
                "/me/organization-memberships?current=true",
                as_user="applicant",
            )
        )
        == 1
    )


async def test_owner_history_is_server_paginated_and_requires_profile_read(workflow):
    w = workflow
    org = await flows.organization(w)
    for _ in range(23):
        w["db"].add(
            OrganizationMembership(
                user_id=w["users"]["applicant"],
                organization_id=uuid.UUID(org["id"]),
                status="LEFT",
                is_primary=False,
            )
        )
    await w["db"].flush()
    response = await w["client"].get(
        "/api/v1/me/organization-memberships?current=false&page=2&page_size=20",
        headers=w["headers"]["applicant"],
    )
    assert response.status_code == 200
    body = response.json()
    assert (
        len(body["data"]) == 3
        and body["meta"]["total_items"] == 23
        and body["meta"]["has_previous"]
    )
    assert all(row["organization_name"] == org["name"] for row in body["data"])
    await flows.call(
        w,
        "GET",
        "/me/organization-memberships?page_size=101",
        as_user="applicant",
        expected=422,
    )
    await flows.call(
        w, "GET", "/me/organization-memberships", as_user="anonymous", expected=401
    )
