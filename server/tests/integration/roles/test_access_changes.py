"""Lost access stops the next request, using the same sign-in as before."""

from datetime import timedelta

import pytest
from sqlalchemy import delete, select, update

from app.core.config import get_settings
from app.modules.auth.services.security import create_access_token
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus
from tests.integration.roles.test_permission_access import access  # noqa: F401
from tests.support.two_areas import NOW, build_area

pytestmark = pytest.mark.asyncio


def by_token(access, user):  # noqa: F811
    """Sign in with a real access token instead of the shared test shortcut."""
    token = create_access_token(
        user.id,
        get_settings(),
        password_changed_at=user.password_changed_at,
        auth_version=user.auth_version,
    )

    async def send(path):
        async with access.signed_in(user, token=token) as request:
            return (await request("GET", path)).status_code

    return send


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ("permission removed", 403),
        ("permission switched off", 403),
        ("role expired", 403),
        ("role switched off", 403),
        ("role changed", 403),
        ("account deactivated", 401),
        ("account deleted", 401),
    ],
)
async def test_lost_access_stops_the_next_request(access, change, status):  # noqa: F811
    user = await access.user("volunteers.view_all")
    send = by_token(access, user)
    path = "/api/v1/admin/volunteers"
    assert await send(path) == 200
    role = select(UserRole.role_id).where(UserRole.user_id == user.id)
    statement = {
        "permission removed": delete(RolePermission).where(
            RolePermission.role_id.in_(role)
        ),
        "permission switched off": update(Permission)
        .where(Permission.code == "volunteers.view_all")
        .values(is_active=False),
        "role expired": update(UserRole)
        .where(UserRole.user_id == user.id)
        .values(expires_at=NOW - timedelta(minutes=1)),
        "role switched off": update(Role)
        .where(Role.id.in_(role))
        .values(is_active=False),
        "role changed": update(UserRole)
        .where(UserRole.user_id == user.id)
        .values(role_id=(await access.system_role("USER")).id),
        "account deactivated": update(User)
        .where(User.id == user.id)
        .values(status=UserStatus.DEACTIVATED),
        "account deleted": update(User)
        .where(User.id == user.id)
        .values(
            status=UserStatus.DEACTIVATED,
            deleted_at=NOW,
            deleted_by_user_id=user.id,
            deletion_reason="Permission check",
        ),
    }[change]
    await access.session.execute(statement.execution_options(synchronize_session=False))
    await access.session.commit()
    assert await send(path) == status


async def test_ended_assignment_closes_the_area(access):  # noqa: F811
    area = await build_area(access, "INSIDE", 0)
    path = f"/api/v1/coordinator/volunteers/{area.volunteer.id}"
    async with access.signed_in(area.cluster) as request:
        assert (await request("GET", path)).status_code == 200
        area.org_assignment.is_active = False
        area.org_assignment.ended_at = NOW
        await access.session.commit()
        assert (await request("GET", path)).status_code in {403, 404}


async def test_pending_clearance_can_view_but_not_change(access):  # noqa: F811
    area = await build_area(access, "INSIDE", 0)
    application = CoordinatorApplication(
        applicant_user_id=area.cluster.id,
        organization_id=area.org.id,
        organization_affiliation_confirmed=True,
        application_type="ORGANIZATION",
        status="APPROVED",
        reason="Clearance check",
        supporting_file_id=area.application.supporting_file_id,
    )
    access.session.add(application)
    await access.session.flush()
    area.org_assignment.source_application_id = application.id
    await access.session.commit()

    membership = f"/api/v1/coordinator/organization-memberships/{area.membership.id}"
    consent = f"/api/v1/coordinator/volunteer-consents/{area.consent.id}"
    portfolio = f"/api/v1/portfolio-records/{area.portfolio.id}"
    volunteer = f"/api/v1/coordinator/volunteers/{area.volunteer.id}"
    event = f"/api/v1/events/{area.event_done.id}"
    changes = [
        ("POST", f"{membership}/approve", {"version": 1}),
        ("POST", f"{consent}/verify", {}),
        ("POST", f"{portfolio}/decision", {"version": 1, "action": "approve"}),
        (
            "PATCH",
            f"/api/v1/admin/organizations/{area.org.id}",
            {"mission": "Changed by a coordinator"},
        ),
        ("POST", f"{event}/cancel", {"reason": "Not cleared yet"}),
        (
            "PATCH",
            f"{event}/participants/{area.registration.id}/attendance",
            {"action": "PRESENT"},
        ),
        ("DELETE", f"/api/v1/events/{area.event_draft.id}", None),
        ("POST", f"/api/v1/users/{area.volunteer.id}/deactivate", None),
    ]
    async with access.signed_in(area.cluster) as request:
        for path in (membership, consent, portfolio, volunteer, event):
            response = await request("GET", path)
            assert response.status_code == 200, (path, response.text)
        for method, path, body in changes:
            response = await request(method, path, json=body)
            assert response.status_code in {403, 404}, (path, response.text)
