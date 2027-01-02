"""Real handlers, one permission at a time, against migrated PostgreSQL.

Route declarations are covered by the contract tests. These find rights that are
checked deeper in the code: extra requirements that make a permission useless on its
own, and private operations that declare no permission.
"""

import json
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.main import app
from app.modules.audit.services import request as audit_request
from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment
from app.modules.locations.models import Location, LocationType
from app.modules.permissions.catalog import GROUP_OPERATIONS
from app.modules.permissions.models import Permission
from app.modules.permissions.services.authorization import get_current_user
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile
from tests.support.factories import make_user
from tests.support.permission_inventory import concrete_path

pytestmark = pytest.mark.asyncio

POLICY = json.loads(
    (Path(__file__).parents[2] / "contracts/permissions/route-policy.json").read_text()
)
# Account deletion and sign-in state belong to the signed-in person, not a permission.
UNDECLARED = [
    row
    for row in POLICY
    if not (row["all"] or row["any"])
    and row["policy"] not in {"public-auth-or-reference", "bearer-stream"}
    and "/auth/" not in row["path"]
    and row["path"] != "/api/v1/me/account/delete"
]


def label(row):
    return f"{row['method']} {row['path'].removeprefix('/api/v1')}"


class Access:
    def __init__(self, connection):
        self.connection = connection
        self.session = self._session()

    def _session(self):
        return AsyncSession(
            bind=self.connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )

    async def user(self, *codes, role: Role | None = None) -> User:
        suffix = uuid.uuid4().hex
        user = make_user(
            id=uuid.uuid4(), email=f"{suffix}@example.com", username=suffix
        )
        user.profile = UserProfile(first_name="Access", last_name="Check")
        self.session.add(user)
        if role is None:
            role = Role(
                code=f"T_{suffix}",
                name=f"Test {suffix}",
                is_active=True,
                is_system_role=False,
            )
            role.permissions = [
                RolePermission(permission_id=permission.id)
                for permission in await self.session.scalars(
                    select(Permission).where(Permission.code.in_(codes))
                )
            ]
            assert len(role.permissions) == len(codes)
            self.session.add(role)
        await self.session.flush()
        self.session.add(UserRole(user_id=user.id, role_id=role.id))
        await self.session.commit()
        return user

    async def system_role(self, code: str) -> Role:
        return (await self.session.scalars(select(Role).where(Role.code == code))).one()

    @asynccontextmanager
    async def signed_in(self, user: User, *, token: str | None = None):
        """Each request gets its own transaction, which is always rolled back.

        With a token, the real sign-in check runs instead of the shortcut.
        """

        async def request(method, path, **kwargs):
            transaction = await self.connection.begin_nested()
            async with self._session() as session:

                async def db():
                    yield session

                async def current_user():
                    return await session.get(User, user.id)

                app.dependency_overrides[get_db] = db
                if token is None:
                    app.dependency_overrides[get_current_user] = current_user
                else:
                    app.dependency_overrides.pop(get_current_user, None)
                try:
                    return await client.request(method, path, **kwargs)
                finally:
                    await session.close()
                    await transaction.rollback()

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="https://api.vmis.test",
            headers={"Origin": "http://localhost:3000"}
            | ({"Authorization": f"Bearer {token}"} if token else {}),
        ) as client:
            yield request


@pytest_asyncio.fixture
async def access(integration_engine, monkeypatch):
    previous = app.dependency_overrides.copy()
    async with integration_engine.connect() as connection:
        transaction = await connection.begin()
        subject = Access(connection)
        # Refused requests are audited in a session of their own. Keep those rows in
        # the rolled-back transaction, or they pile up ahead of later tests' events.
        monkeypatch.setattr(
            audit_request, "get_session_factory", lambda: subject._session
        )
        try:
            yield subject
        finally:
            await subject.session.close()
            await transaction.rollback()
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous)


async def _status(request, row):
    body = {} if row["method"] == "GET" else {"json": {}}
    response = await request(row["method"], concrete_path(row), **body)
    assert response.status_code != 500, (label(row), response.text)
    return response.status_code


async def test_account_without_permissions_reaches_only_own_or_published_data(access):
    async with access.signed_in(await access.user()) as request:
        opened = {
            label(row) for row in UNDECLARED if await _status(request, row) == 200
        }
    assert opened == {
        "GET /announcements",
        "GET /announcements/feed",
        "GET /assistant/conversations",
        "GET /feedback/form",
        "GET /feedback/submissions/me",
        "GET /lookups/skills",
        "GET /me/account",
        "GET /me/avatar",
        "GET /me/coordinator-application-drafts",
        "GET /me/coordinator-applications",
        "GET /me/notification-preferences",
        "GET /me/notifications",
        "GET /me/notifications/unread-count",
        "GET /me/onboarding-status",
        "GET /me/public-coordinator-eligibility",
        "GET /me/volunteer-eligibility",
        "GET /resources",
        "GET /resources/categories",
        "POST /announcements/read-all",
        "POST /me/notifications/read-all",
    }


VOLUNTEERS = {"volunteers.view_all", "volunteers.view_scoped"}
SKILLS = {"portfolio.review_all", "portfolio.review_scoped"}
OPENED_BY = {
    "GET /achievement-categories": {"catalogs.administer"},
    "GET /achievement-categories/{identifier}": {"catalogs.administer"},
    "GET /admin/portfolio-review-settings": {"system.configure"},
    "GET /portfolio-records": SKILLS,
    "GET /portfolio-records/{identifier}": SKILLS,
    "GET /portfolio-records/{identifier}/avatar-url": SKILLS,
    "GET /portfolio-records/{identifier}/document-url": SKILLS,
}


async def test_undeclared_staff_reads_need_the_expected_permission(access):
    rows = {label(row): row for row in UNDECLARED}
    for name, permissions in OPENED_BY.items():
        for code in permissions:
            async with access.signed_in(await access.user(code)) as request:
                assert await _status(request, rows[name]) != 403, (name, code)
        others = GROUP_OPERATIONS.keys() - permissions
        async with access.signed_in(await access.user(*others)) as request:
            assert await _status(request, rows[name]) == 403, name


# Rights the code asks for beyond the declared one. Remove an entry once it is fixed.
KNOWN_DEEPER_REQUIREMENTS = {
    # Another person's full profile is for the Administrator role only.
    **{
        code: {"GET /admin/users/{user_id}/portfolio"}
        for code in ("accounts.view", "accounts.administer", "accounts.remove")
    },
    # The default submission mode depends on a coordinator's own assignment.
    "events.run": {"GET /events/submission-policy"},
    # Area review of requests is off in the default settings.
    "organizations.requests_assigned": {
        "GET /admin/organization-registration-requests",
        "GET /admin/organization-registration-requests/summary",
    },
    # Other roles view the programme overview only, and only with all areas.
    "reports.view": {
        "GET /admin/reports/consolidated/{report_id}",
        "GET /admin/reports/overview",
        "GET /admin/reports/overview/export.xlsx",
        "GET /admin/reports/system",
        "GET /admin/reports/system/{report_id}",
        "GET /admin/reports/system/{report_id}/export.docx",
        "GET /admin/reports/system/{report_id}/export.xlsx",
        "GET /admin/reports/yvia-period/list",
    },
    "reports.administer": {"GET /programme-reports/routing"},
    # The volunteer shortlist kind needs the volunteer directory.
    **{
        code: {
            "GET /volunteer-shortlists",
            "GET /volunteer-shortlists/{identifier}",
            "GET /volunteer-shortlists/{identifier}/selection/report",
            "GET /volunteer-shortlists/{identifier}/selection/results",
            "GET /volunteer-shortlists/{identifier}/volunteers",
        }
        for code in ("coordinators.assignments_view", "coordinators.administer")
    },
    # An unknown volunteer is reported as out of scope.
    **{
        code: {
            f"GET /{prefix}/volunteers/{{user_id}}{suffix}"
            for prefix in ("admin", "coordinator")
            for suffix in ("", "/avatar-url")
        }
        for code in VOLUNTEERS
    },
}


async def test_each_permission_alone_can_read_what_it_declares(access):
    refused: dict[str, set[str]] = {}
    for code, operations in GROUP_OPERATIONS.items():
        rows = [
            row
            for row in POLICY
            if row["method"] == "GET"
            and (row["all"] or row["any"])
            and operations.issuperset(row["all"])
            and all(operations.intersection(choices) for choices in row["any"])
        ]
        if not rows:
            continue
        async with access.signed_in(await access.user(code)) as request:
            if denied := {
                label(row) for row in rows if await _status(request, row) == 403
            }:
                refused[code] = denied
    assert refused == KNOWN_DEEPER_REQUIREMENTS


async def test_coordinator_account_list_is_limited_to_the_assigned_area(access):
    role = await access.system_role("CLUSTER_COORDINATOR")
    code = await access.session.scalar(
        select(Permission).where(Permission.code == "accounts.view")
    )
    access.session.add(RolePermission(role_id=role.id, permission_id=code.id))
    outsider = await access.user()
    async with access.signed_in(await access.user(role=role)) as request:
        response = await request(
            "GET", "/api/v1/users", params={"search": outsider.email}
        )
    assert response.status_code == 403 or response.json()["data"] == []


@pytest.mark.parametrize("target", ["CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"])
async def test_coordinators_cannot_manage_each_other(access, target):
    # Both users hold the same permissions, so only this rule keeps them apart.
    area = await access.session.scalar(
        select(Location.id)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(LocationType.code == "DZONGKHAG", Location.is_active.is_(True))
        .limit(1)
    )
    assert area, "Seed geography in the disposable database first"
    actor = await access.user(role=await access.system_role("DZONGKHAG_COORDINATOR"))
    colleague = await access.user(role=await access.system_role(target))
    member = await access.user(role=await access.system_role("USER"))
    colleague.profile.location_id = member.profile.location_id = area
    access.session.add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=actor.id,
            administrative_area_id=area,
            is_active=True,
            started_at=datetime.now(UTC) - timedelta(days=1),
        )
    )
    await access.session.commit()
    async with access.signed_in(actor) as request:
        for user, status in ((member, 200), (colleague, 403)):
            response = await request("POST", f"/api/v1/users/{user.id}/deactivate")
            assert response.status_code == status, response.text


async def test_role_choices_include_only_roles_the_person_can_assign(access):
    user = await access.user("accounts.administer")
    async with access.signed_in(user) as request:
        response = await request("GET", "/api/v1/lookups/roles")
    assert "Administrator" not in {row["name"] for row in response.json()["data"]}


async def test_administrator_role_keeps_role_management(access):
    role = await access.system_role("ADMIN")
    keep = [
        str(item)
        for item in await access.session.scalars(
            select(RolePermission.permission_id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                RolePermission.role_id == role.id,
                Permission.code != "access.administer",
            )
        )
    ]
    async with access.signed_in(await access.user(role=role)) as request:
        response = await request(
            "PUT",
            f"/api/v1/roles/{role.id}/permissions",
            json={"permission_ids": keep},
        )
    assert response.status_code in {409, 422}, response.text
