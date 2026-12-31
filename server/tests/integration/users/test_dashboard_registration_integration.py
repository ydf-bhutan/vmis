"""Cross-branch contracts against the migrated disposable PostgreSQL database."""

import uuid

import pytest
from sqlalchemy import func, select

from app.modules.audit.models import AuditOutbox
from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.account_link_tokens import token_for
from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment
from app.modules.emails.models import EmailJob
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.locations.models import Location
from app.modules.onboarding.services.common import now
from app.modules.organizations.models import OrganizationMembership
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import UserProfile
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def management_headers(w):
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    for permission in (
        await w["db"].scalars(
            select(Permission).where(
                Permission.code.in_(
                    [
                        "users.read",
                        "users.create",
                        "users.update",
                        "users.activate",
                        "users.deactivate",
                        "roles.assign",
                        "roles.read",
                        "permissions.read",
                        "users.send_recovery_link",
                    ]
                )
            )
        )
    ).all():
        if await w["db"].get(RolePermission, (role.id, permission.id)) is None:
            w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await w["db"].flush()
    return w["headers"]["admin"]


async def invitation(w, **overrides):
    role = await w["db"].scalar(select(Role).where(Role.code == "USER"))
    return dict(
        email="invited-integration@example.com",
        first_name="Invited",
        last_name="Person",
        role_id=str(role.id),
        **overrides,
    )


async def test_dashboard_invitation_registration_profile_and_recovery_use_one_account(
    workflow,
):
    w = workflow
    headers = await management_headers(w)
    response = await w["client"].post(
        "/api/v1/users", json=await invitation(w), headers=headers
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    user_id = uuid.UUID(data["id"])
    assert data["status"] == "PENDING" and data["first_name"] == "Invited"
    assert data["username"].startswith("invited.person.")
    assert not {
        "qualification",
        "organization",
        "volunteer_term",
        "country",
    }.intersection(data)
    profile = await w["db"].get(UserProfile, user_id)
    assert profile.country_id is None and profile.location_id is None
    assert profile.programme_id is None
    assert (
        await w["db"].scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user_id
            )
        )
        is None
    )
    job = await w["db"].scalar(
        select(EmailJob).where(EmailJob.recipient_user_id == user_id)
    )
    action = await w["db"].get(AccountActionToken, uuid.UUID(job.context["token_id"]))
    assert set(job.context) == {"token_id"}
    token = token_for(action.id, w["settings"])
    message = await render(
        w["db"],
        job,
        w["settings"].model_copy(update={"email_from_address": "no-reply@example.com"}),
    )
    assert token in message.get_body(preferencelist=("plain",)).get_content()
    response = await w["client"].post(
        "/api/v1/auth/set-password",
        json={"token": token, "password": "integration-password-123"},
    )
    assert response.status_code == 200, response.text
    with pytest.raises(SuppressedEmail):
        await render(w["db"], job, w["settings"])
    response = await w["client"].post(
        "/api/v1/auth/login",
        json={"email": data["email"], "password": "integration-password-123"},
    )
    assert response.status_code == 200, response.text
    user_headers = {
        "Authorization": "Bearer " + response.json()["data"]["access_token"]
    }
    assert (
        await w["client"].get("/api/v1/auth/me", headers=user_headers)
    ).status_code == 200
    # Full-name-only invitations can read and complete the shared profile.
    assert (
        await w["client"].get("/api/v1/me/profile", headers=user_headers)
    ).status_code == 200
    response = await w["client"].patch(
        "/api/v1/me/profile",
        headers=user_headers,
        json={
            "first_name": "Updated",
            "last_name": "Volunteer",
            "location_id": w["area"],
        },
    )
    assert response.status_code == 200, response.text
    response = await w["client"].get(f"/api/v1/users/{user_id}", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["full_name"] == "Updated Volunteer"
    response = await w["client"].get("/api/v1/users?dzongkhag=Thimphu", headers=headers)
    assert user_id in {uuid.UUID(row["id"]) for row in response.json()["data"]}
    # Valid split names can exceed the dashboard's historical name column.
    names = {"first_name": "A" * 100, "last_name": "B" * 100}
    response = await w["client"].patch(
        "/api/v1/me/profile", headers=user_headers, json=names
    )
    assert response.status_code == 200, response.text
    response = await w["client"].get(f"/api/v1/users/{user_id}", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["full_name"] == " ".join(names.values())
    response = await w["client"].post(
        f"/api/v1/users/{user_id}/recovery-link", headers=headers
    )
    assert response.status_code == 200 and "queued" in response.json()["message"]
    history = list(
        await w["db"].scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_id"].astext == str(user_id)
            )
        )
    )
    actions = {item["action"] for item in history}
    assert {
        "CREATED",
        "INVITATION_ACCEPTED",
        "SIGN_IN",
        "UPDATED",
        "ACCOUNT_LINK_QUEUED",
    } <= actions
    created = next(item for item in history if item["action"] == "CREATED")
    assert created["target_snapshot"] == {
        "name": "Invited Person",
        "email": data["email"],
    }
    assert any(
        item["target_snapshot"].get("name") == "Updated Volunteer" for item in history
    )
    assert token not in str(history)
    assert "integration-password-123" not in str(history)


async def test_dzongkhag_dashboard_requires_live_scope_and_cannot_assign_admin(
    workflow,
):
    w = workflow
    user_id = w["users"]["applicant"]
    role = await w["db"].scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    await assign_account_role(w["db"], user_id, role)
    await w["db"].flush()
    headers = w["headers"]["applicant"]
    response = await w["client"].get("/api/v1/users", headers=headers)
    assert response.status_code == 403
    sarpang = await w["db"].scalar(
        select(Location).where(Location.name == "Sarpang", Location.parent_id.is_(None))
    )
    assignment = AdministrativeAreaCoordinatorAssignment(
        user_id=user_id,
        administrative_area_id=sarpang.id,
        started_at=now(),
        is_active=True,
        source="ADMIN_MANUAL",
    )
    w["db"].add(assignment)
    await w["db"].flush()
    response = await w["client"].post(
        "/api/v1/users", headers=headers, json=await invitation(w)
    )
    assert response.status_code == 403, response.text
    response = await w["client"].get(
        f"/api/v1/users/{w['users']['volunteer']}", headers=headers
    )
    assert response.status_code == 404
    admin_role = await w["db"].scalar(select(Role).where(Role.code == "ADMIN"))
    payload = await invitation(w)
    payload.update(email="escalation@example.com", role_id=str(admin_role.id))
    before = await w["db"].scalar(select(func.count()).select_from(EmailJob))
    response = await w["client"].post("/api/v1/users", headers=headers, json=payload)
    assert response.status_code == 403, response.text
    assert await w["db"].scalar(select(func.count()).select_from(EmailJob)) == before
    assignment.is_active = False
    await w["db"].flush()
    assert (await w["client"].get("/api/v1/users", headers=headers)).status_code == 403
