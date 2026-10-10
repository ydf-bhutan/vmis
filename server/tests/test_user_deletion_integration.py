"""User deletion permissions, retention, credential revocation, and atomicity."""

import uuid
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
import test_onboarding_integration as flows
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.services.auth import (
    rotate_refresh,
    set_password_from_account_token,
)
from app.modules.auth.services.security import hash_refresh_token
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.emails.models import EmailJob
from app.modules.onboarding.models import AuditLog, EmailVerification
from app.modules.onboarding.services.common import now
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile, UserStatus

api = flows.api
files_api = flows.files_api
workflow = flows.workflow
pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def deletion(workflow):
    w = workflow
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    for code in (
        "users.delete",
        "users.read",
        "users.update",
        "users.activate",
        "users.deactivate",
        "users.resend_invitation",
        "users.send_recovery_link",
    ):
        permission = await w["db"].scalar(
            select(Permission).where(Permission.code == code)
        )
        w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await w["db"].commit()
    return w


async def remove(w, *, target="volunteer", actor="admin", body=None, expected=204):
    user = await w["db"].get(User, w["users"][target])
    response = await w["client"].request(
        "DELETE",
        f"/api/v1/users/{user.id}",
        headers=w["headers"].get(actor, {}),
        json=body
        if body is not None
        else {
            "confirmation_email": user.email,
            "reason": "Remove synthetic test account",
        },
    )
    assert response.status_code == expected, response.text
    if expected == 204:
        assert not response.content
    return response


async def credentials(w):
    identifier = w["users"]["volunteer"]
    user = await w["db"].get(User, identifier)
    timestamp = now()
    session = AuthSession(
        user_id=identifier,
        token_hash=hash_refresh_token("user-delete-test-refresh"),
        expires_at=timestamp + timedelta(days=1),
    )
    action = AccountActionToken(
        user_id=identifier,
        token_hash=hash_refresh_token("user-delete-test-action"),
        purpose="RECOVERY",
        expires_at=timestamp + timedelta(hours=1),
    )
    verification = EmailVerification(
        user_id=identifier,
        email=user.email,
        token_hash="d" * 64,
        expires_at=timestamp + timedelta(hours=1),
    )
    job = EmailJob(
        recipient_user_id=identifier,
        recipient_email=user.email,
        template_name="TRANSACTIONAL",
        context={},
        idempotency_key="deletion-test-email",
    )
    w["db"].add_all([session, action, verification, job])
    await w["db"].commit()
    return session.id, action.id, verification.id, job.id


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
    from app.modules.organizations.models import OrganizationMembership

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
    audit = await w["db"].scalar(
        select(AuditLog).where(
            AuditLog.entity_id == identifier, AuditLog.action == "DELETED"
        )
    )
    assert audit.actor_user_id == w["users"]["admin"]
    assert audit.changes["reason"] == user.deletion_reason
    with pytest.raises(HTTPException) as refresh_error:
        await rotate_refresh(w["db"], "user-delete-test-refresh", w["settings"])
    assert refresh_error.value.status_code == 401
    with pytest.raises(HTTPException) as recovery_error:
        await set_password_from_account_token(
            w["db"], "user-delete-test-action", "new-password-test-123"
        )
    assert recovery_error.value.status_code == 400
    await remove(w)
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
    w["db"].add(UserRole(user_id=w["users"]["other_volunteer"], role_id=admin_role.id))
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


async def test_active_coordinator_assignment_must_be_ended_before_deletion(deletion):
    w = deletion
    org = await flows.organization(w)
    assignment = OCA(
        user_id=w["users"]["volunteer"],
        organization_id=uuid.UUID(org["id"]),
        started_at=now(),
        source="ADMIN_MANUAL",
        assigned_by_user_id=w["users"]["admin"],
    )
    w["db"].add(assignment)
    await w["db"].commit()
    result = await remove(w, expected=409)
    assert "coordinator assignments" in result.json()["detail"]
    assignment.is_active = assignment.is_primary = False
    assignment.ended_at = now()
    await w["db"].commit()
    await remove(w)
    assert await w["db"].get(OCA, assignment.id) is not None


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
    w["db"].add(UserRole(user_id=w["users"]["admin"], role_id=role.id))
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
