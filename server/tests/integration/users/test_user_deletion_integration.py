from app.modules.audit.services.ingestion import drain_batch
from tests.support import deletion as fixture_support

pytestmark = fixture_support.pytestmark

import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.modules.audit.models import AuditLog
from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.services.auth import (
    rotate_refresh,
    set_password_from_account_token,
)
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.emails.models import EmailJob
from app.modules.emails.services.reviewers import reviewer_page
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.organizations.models import (
    MembershipAction,
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.permissions.catalog import permission_groups_for
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.testimonials.models import Testimonial as StoryRecord
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.models import VolunteerConsent
from tests.support import onboarding as flows
from tests.support.deletion import credentials, remove


async def test_deleted_account_submissions_leave_review_queues(workflow):
    w = workflow
    org = await flows.organization(w)
    membership_queue = "/coordinator/organization-memberships"

    async def submit_membership(owner):
        return await flows.call(
            w,
            "POST",
            "/me/organization-memberships",
            {"organization_id": org["id"]},
            as_user=owner,
            expected=201,
        )

    member = await submit_membership("volunteer")
    active_member = await submit_membership("other_volunteer")
    consent = await flows.consent(w, org["id"])
    active_consent = await flows.consent(w, org["id"], as_user="other_volunteer")
    application = await flows.application(w, org["id"], as_user="volunteer")
    org_request = await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "organization_name": "Synthetic Youth Group",
            "organization_type_id": w["type"],
            "location_id": w["area"],
            "registration_status": "NOT_REGISTERED",
        },
        as_user="volunteer",
        expected=201,
    )
    story = StoryRecord(
        submitter_user_id=w["users"]["volunteer"],
        title="Volunteer experience",
        experience_description="I supported a community activity.",
        lessons_learned="I learned to work in a team.",
        status="PENDING",
    )
    w["db"].add(story)
    await w["db"].commit()
    items = [
        (
            membership_queue,
            member,
            OrganizationMembership,
            "approve",
            {"version": member["version"]},
        ),
        ("/admin/volunteer-consents", consent, VolunteerConsent, "verify", {}),
        (
            "/admin/coordinator-applications",
            application,
            CoordinatorApplication,
            "approve",
            {},
        ),
        (
            "/admin/organization-registration-requests",
            org_request,
            OrganizationRegistrationRequest,
            "approve",
            {},
        ),
        ("/admin/testimonials", {"id": str(story.id)}, StoryRecord, "publish", {}),
    ]
    for queue, row, *_ in items:
        listed = await flows.call(w, "GET", f"{queue}?status=PENDING")
        assert row["id"] in {item["id"] for item in listed}

    events = await w["db"].scalars(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "organization_membership.REVIEW_REQUIRED"
        )
    )
    review_event = next(
        event for event in events if event.payload["entity_id"] == member["id"]
    )
    assert (await reviewer_page(w["db"], review_event, w["settings"]))[0]
    await remove(w)

    for queue, row, model, action, body in items:
        listed = await flows.call(w, "GET", f"{queue}?status=PENDING")
        assert row["id"] not in {item["id"] for item in listed}
        path = f"{queue}/{row['id']}"
        await flows.call(w, "GET", path, expected=404)
        await flows.call(w, "POST", f"{path}/{action}", body, expected=404)
        retained = await w["db"].get(
            model, uuid.UUID(row["id"]), populate_existing=True
        )
        assert retained is not None and retained.status == "PENDING"

    for route, expected in (
        (membership_queue, active_member),
        ("/admin/volunteer-consents", active_consent),
    ):
        response = await w["client"].get(
            f"/api/v1{route}?status=PENDING&page_size=1", headers=w["headers"]["admin"]
        )
        assert response.status_code == 200, response.text
        assert response.json()["meta"]["total_items"] == 1
        assert [row["id"] for row in response.json()["data"]] == [expected["id"]]

    await flows.call(
        w,
        "GET",
        f"/admin/volunteer-consents/{consent['id']}/document-url",
        expected=404,
    )
    await flows.call(
        w,
        "GET",
        f"/coordinator-applications/{application['id']}/supporting-document-url",
        expected=404,
    )
    await w["db"].refresh(review_event)
    assert await reviewer_page(w["db"], review_event, w["settings"]) == (
        [],
        None,
        False,
    )
    assert (
        await w["db"].scalar(
            select(MembershipAction.id).where(
                MembershipAction.membership_id == uuid.UUID(member["id"])
            )
        )
        is not None
    )


async def test_delete_retains_profile_history_and_revokes_all_credentials(deletion):
    w = deletion
    ids = await credentials(w)
    org = await flows.organization(w)
    membership = await flows.member(w, org["id"])
    before = await w["db"].scalar(select(func.count()).select_from(User))
    await remove(w)
    identifier = w["users"]["volunteer"]
    user = await w["db"].get(User, identifier, populate_existing=True)
    assert user.status == UserStatus.DEACTIVATED
    assert user.deleted_at and user.deleted_by_user_id == w["users"]["admin"]
    assert user.deletion_reason == "Remove synthetic test account"
    assert await w["db"].scalar(select(func.count()).select_from(User)) == before
    assert await w["db"].get(UserProfile, identifier) is not None
    assert (
        await w["db"].get(OrganizationMembership, uuid.UUID(membership["id"]))
        is not None
    )
    for model, record_id, field in [
        (AuthSession, ids[0], "revoked_at"),
        (AccountActionToken, ids[1], "used_at"),
        (EmailVerification, ids[2], "consumed_at"),
    ]:
        assert getattr(
            await w["db"].get(model, record_id, populate_existing=True), field
        )
    assert (
        await w["db"].get(EmailJob, ids[3], populate_existing=True)
    ).status == "CANCELLED"
    users = await flows.call(w, "GET", "/users")
    assert str(identifier) not in {row["id"] for row in users}
    volunteers = await flows.call(w, "GET", "/admin/volunteers")
    assert str(identifier) not in {row["user_id"] for row in volunteers}
    for method, path, payload in [
        ("GET", f"/users/{identifier}", None),
        ("POST", f"/users/{identifier}/activate", None),
        ("PATCH", f"/users/{identifier}/status", {"status": "ACTIVE"}),
        ("POST", f"/users/{identifier}/recovery-link", None),
    ]:
        await flows.call(w, method, path, payload, expected=404)
    await flows.call(w, "GET", "/auth/me", as_user="volunteer", expected=401)
    await flows.call(
        w,
        "POST",
        "/auth/login",
        {"email": user.email, "password": "location-test-password-123"},
        as_user="anonymous",
        expected=401,
    )
    await w["db"].commit()
    await drain_batch(w["db"])
    audit = await w["db"].scalar(
        select(AuditLog).where(
            AuditLog.entity_id == identifier, AuditLog.action == "DELETED"
        )
    )
    assert audit.actor_user_id == w["users"]["admin"]
    assert audit.reason_code == "ACCOUNT_DELETED"
    assert audit.changes["before"] == {"status": "ACTIVE"}
    assert audit.target_snapshot["email"] == user.email
    with pytest.raises(HTTPException) as refresh_error:
        await rotate_refresh(w["db"], "user-delete-test-refresh", w["settings"])
    assert refresh_error.value.status_code == 401
    with pytest.raises(HTTPException) as recovery_error:
        await set_password_from_account_token(
            w["db"], "user-delete-test-action", "new-password-test-123"
        )
    assert recovery_error.value.status_code == 400
    await remove(w)
    await w["db"].commit()
    await drain_batch(w["db"])
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.entity_id == identifier, AuditLog.action == "DELETED")
        )
        == 1
    )


@pytest.mark.parametrize("actor,status", [("anonymous", 401), ("volunteer", 403)])
async def test_delete_requires_dedicated_permission(deletion, actor, status):
    await remove(deletion, actor=actor, expected=status)


async def test_delete_rejects_self_administrators_and_wrong_confirmation(deletion):
    w = deletion
    await remove(w, target="admin", expected=409)
    admin_role = await w["db"].scalar(select(Role).where(Role.code == "ADMIN"))
    await assign_account_role(w["db"], w["users"]["other_volunteer"], admin_role)
    await w["db"].commit()
    await remove(w, target="other_volunteer", expected=409)
    await remove(
        w,
        body={
            "confirmation_email": "wrong@example.com",
            "reason": "Incorrect confirmation",
        },
        expected=422,
    )
    await remove(
        w,
        body={"confirmation_email": "location-user@example.com", "reason": "  "},
        expected=422,
    )
    assert (await w["db"].get(User, w["users"]["volunteer"])).deleted_at is None


@pytest.mark.parametrize("model", [OCA, ACA])
async def test_managed_deletion_ends_active_coordinator_assignment(deletion, model):
    w = deletion
    target = (
        {"organization_id": uuid.UUID((await flows.organization(w))["id"])}
        if model is OCA
        else {"administrative_area_id": uuid.UUID(w["area"])}
    )
    assignment = model(
        user_id=w["users"]["volunteer"],
        **target,
        started_at=now(),
        source="ADMIN_MANUAL",
        assigned_by_user_id=w["users"]["admin"],
    )
    w["db"].add(assignment)
    await w["db"].commit()
    assignment_id = assignment.id
    await remove(w)
    await remove(w)
    retained = await w["db"].get(model, assignment_id, populate_existing=True)
    user = await w["db"].get(User, w["users"]["volunteer"], populate_existing=True)
    assert retained.user_id == user.id
    assert not retained.is_active and retained.ended_at == user.deleted_at
    await w["db"].commit()
    await drain_batch(w["db"])
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(
                AuditLog.entity_type == "coordinator_assignment",
                AuditLog.entity_id == assignment_id,
                AuditLog.action == "DEACTIVATED",
            )
        )
        == 1
    )


async def test_audit_failure_rolls_back_deletion_and_revocation(deletion, monkeypatch):
    w = deletion
    identifier = w["users"]["volunteer"]
    ids = await credentials(w)
    monkeypatch.setattr(
        "app.modules.users.services.deletion.emit",
        AsyncMock(side_effect=RuntimeError("Audit unavailable")),
    )
    with pytest.raises(RuntimeError, match="Audit unavailable"):
        await remove(w)
    user = await w["db"].get(User, identifier, populate_existing=True)
    assert user.deleted_at is None and user.status == UserStatus.ACTIVE
    assert (
        await w["db"].get(AuthSession, ids[0], populate_existing=True)
    ).revoked_at is None
    assert (
        await w["db"].get(EmailJob, ids[3], populate_existing=True)
    ).status == "PENDING"


async def test_database_blocks_reactivation_of_deleted_account(deletion):
    w = deletion
    await remove(w)
    with pytest.raises(IntegrityError, match="ck_users_deleted_status"):
        async with w["db"].begin_nested():
            await w["db"].execute(
                update(User)
                .where(User.id == w["users"]["volunteer"])
                .values(status=UserStatus.ACTIVE)
            )


async def test_coordinator_with_delete_permission_cannot_delete_outside_scope(deletion):
    w = deletion
    from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment

    role = await w["db"].scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    await assign_account_role(w["db"], w["users"]["admin"], role)
    permissions = await w["db"].scalars(
        select(Permission.id).where(
            Permission.code.in_(permission_groups_for("users.delete")),
            Permission.id.not_in(
                select(RolePermission.permission_id).where(
                    RolePermission.role_id == role.id
                )
            ),
        )
    )
    for permission_id in permissions:
        w["db"].add(RolePermission(role_id=role.id, permission_id=permission_id))
    w["db"].add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=w["users"]["admin"],
            administrative_area_id=uuid.UUID(w["area"]),
            started_at=now(),
            source="ADMIN_MANUAL",
            assigned_by_user_id=w["users"]["admin"],
        )
    )
    await w["db"].commit()
    await remove(w, expected=404)
    assert (await w["db"].get(User, w["users"]["volunteer"])).deleted_at is None


async def test_missing_target_is_not_found(deletion):
    response = await deletion["client"].request(
        "DELETE",
        f"/api/v1/users/{uuid.uuid4()}",
        headers=deletion["headers"]["admin"],
        json={"confirmation_email": "absent@example.com", "reason": "Missing account"},
    )
    assert response.status_code == 404


async def test_owner_deletion_reauthenticates_and_revokes_credentials(deletion):
    w = deletion
    ids = await credentials(w)
    path = "/api/v1/me/account/delete"
    headers = w["headers"]["volunteer"]
    bad = await w["client"].post(
        path, headers=headers, json={"current_password": "wrong"}
    )
    assert bad.status_code == 400
    user = await w["db"].get(User, w["users"]["volunteer"], populate_existing=True)
    assert user.deleted_at is None and user.failed_login_attempts == 1
    response = await w["client"].post(
        path, headers=headers, json={"current_password": "location-test-password-123"}
    )
    assert response.status_code == 200, response.text
    assert "vmis_refresh=" in response.headers["set-cookie"]
    user = await w["db"].get(User, user.id, populate_existing=True)
    assert user.deleted_at and user.deleted_by_user_id == user.id
    assert await w["db"].get(UserProfile, user.id) is not None
    assert (await w["db"].get(AuthSession, ids[0], populate_existing=True)).revoked_at
    assert (
        await w["db"].get(AccountActionToken, ids[1], populate_existing=True)
    ).used_at
    assert (
        await w["db"].get(EmailVerification, ids[2], populate_existing=True)
    ).consumed_at
    assert (
        await w["db"].get(EmailJob, ids[3], populate_existing=True)
    ).status == "CANCELLED"
    await flows.call(w, "GET", "/auth/me", as_user="volunteer", expected=401)


async def test_owner_deletion_lockout_and_administrator_self_deletion(deletion):
    w = deletion
    path = "/api/v1/me/account/delete"
    for _ in range(5):
        response = await w["client"].post(
            path, headers=w["headers"]["volunteer"], json={"current_password": "wrong"}
        )
        assert response.status_code == 400
    response = await w["client"].post(
        path,
        headers=w["headers"]["volunteer"],
        json={"current_password": "location-test-password-123"},
    )
    assert response.status_code == 429
    response = await w["client"].post(
        path,
        headers=w["headers"]["admin"],
        json={"current_password": "location-test-password-123"},
    )
    assert response.status_code == 200, response.text
    admin = await w["db"].get(User, w["users"]["admin"], populate_existing=True)
    assert admin.deleted_at is not None


@pytest.mark.parametrize("model", [OCA, ACA])
async def test_owner_deletion_ends_active_coordinator_assignment(deletion, model):
    w = deletion
    target = (
        {"organization_id": uuid.UUID((await flows.organization(w))["id"])}
        if model is OCA
        else {"administrative_area_id": uuid.UUID(w["area"])}
    )
    assignment = model(
        user_id=w["users"]["volunteer"],
        **target,
        started_at=now(),
        source="ADMIN_MANUAL",
        assigned_by_user_id=w["users"]["admin"],
    )
    w["db"].add(assignment)
    await w["db"].commit()
    assignment_id = assignment.id
    response = await w["client"].post(
        "/api/v1/me/account/delete",
        headers=w["headers"]["volunteer"],
        json={"current_password": "location-test-password-123"},
    )
    assert response.status_code == 200, response.text
    user = await w["db"].get(User, w["users"]["volunteer"], populate_existing=True)
    retained = await w["db"].get(model, assignment_id, populate_existing=True)
    assert not retained.is_active and retained.ended_at == user.deleted_at
    await w["db"].commit()
    await drain_batch(w["db"])
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(
                AuditLog.entity_type == "coordinator_assignment",
                AuditLog.entity_id == assignment_id,
                AuditLog.action == "DEACTIVATED",
            )
        )
        == 1
    )
    await flows.call(w, "GET", "/auth/me", as_user="volunteer", expected=401)
