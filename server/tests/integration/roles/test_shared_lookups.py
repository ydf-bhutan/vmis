"""A page's own permission is enough for its filters, and reveals nothing more."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.modules.audit.models import AuditLog
from app.modules.coordinators.models import (
    CoordinatorApplication,
    OrganizationCoordinatorAssignment,
)
from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import Event
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationType,
)
from app.modules.organizations.routers.admin import (
    OPTIONS_FOR_ALL,
    OPTIONS_FOR_ASSIGNED,
)
from app.modules.permissions.catalog import GROUP_OPERATIONS
from app.modules.users.models import UserStatus
from app.modules.users.services.people_options import PEOPLE_LISTS
from tests.integration.roles.test_permission_access import access  # noqa: F401

pytestmark = pytest.mark.asyncio
PEOPLE = "/api/v1/lookups/users"
ORGANIZATIONS = "/api/v1/admin/organizations/options"


def codes_with(operation):
    return [code for code, items in GROUP_OPERATIONS.items() if operation in items]


async def organization(access, name):  # noqa: F811
    kind = await access.session.scalar(select(OrganizationType).limit(1))
    if kind is None:
        kind = OrganizationType(code=uuid.uuid4().hex[:20], name=uuid.uuid4().hex)
        access.session.add(kind)
        await access.session.flush()
    row = Organization(name=name, organization_type_id=kind.id, status="ACTIVE")
    access.session.add(row)
    await access.session.commit()
    return row


async def coordinator(access, org):  # noqa: F811
    user = await access.user(role=await access.system_role("CLUSTER_COORDINATOR"))
    access.session.add(
        OrganizationCoordinatorAssignment(
            user_id=user.id,
            organization_id=org.id,
            started_at=datetime.now(UTC) - timedelta(days=1),
            source="ADMIN_MANUAL",
        )
    )
    await access.session.commit()
    return user


async def application(access, user):  # noqa: F811
    letter = File(
        bucket="test",
        object_key=uuid.uuid4().hex,
        original_filename="letter.pdf",
        mime_type="application/pdf",
        size_bytes=128,
        status=FileStatus.READY,
        verified_at=datetime.now(UTC),
        detected_mime_type="application/pdf",
        is_temporary=False,
        purpose="COORDINATOR_SUPPORTING_DOCUMENT",
        uploaded_by_user_id=user.id,
    )
    access.session.add(letter)
    await access.session.flush()
    org = await organization(access, f"Applied {uuid.uuid4()}")
    row = CoordinatorApplication(
        applicant_user_id=user.id,
        organization_id=org.id,
        organization_affiliation_confirmed=True,
        application_type="ORGANIZATION",
        status="PENDING",
        reason="Lookup check",
        supporting_file_id=letter.id,
    )
    access.session.add(row)
    await access.session.commit()
    return row


async def people(request, purpose, **params):
    response = await request("GET", PEOPLE, params={"for": purpose, **params})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    rows = response.json()["data"]
    assert all(set(row) == {"id", "name", "avatar_file_id"} for row in rows)
    return {row["id"] for row in rows}


async def test_each_people_list_needs_only_its_own_permission(access):  # noqa: F811
    creator, outsider = await access.user(), await access.user()
    applicant, blocked = await access.user(), await access.user()
    blocked.status = UserStatus.SUSPENDED
    admin = await access.user(role=await access.system_role("ADMIN"))
    helper = await coordinator(
        access, await organization(access, f"Lookup {uuid.uuid4()}")
    )
    await application(access, applicant)
    kind = EventType(name=f"Lookup {uuid.uuid4()}")
    access.session.add(kind)
    await access.session.flush()
    start = datetime.now(UTC) + timedelta(days=5)
    event = Event(
        title="Lookup event",
        event_type_id=kind.id,
        created_by_user_id=creator.id,
        start_at=start,
        end_at=start + timedelta(hours=2),
        registration_closes_at=start - timedelta(days=1),
        venue_name="Hall",
        capacity=10,
        service_hours=2,
        status="OPEN",
        published_at=datetime.now(UTC),
    )
    access.session.add_all(
        [
            event,
            AuditLog(
                actor_user_id=creator.id,
                action="SIGN_IN",
                entity_type="users",
                entity_id=creator.id,
                changes={},
            ),
        ]
    )
    await access.session.commit()
    everyone = (creator, outsider, applicant, blocked, admin, helper)
    listed = {
        "audit-logs": {creator},
        "coordinator-applications": {applicant},
        "appoint-coordinator": {creator, outsider, applicant, helper},
        "event-coordinators": {helper},
    }
    assert listed.keys() == PEOPLE_LISTS.keys()

    for purpose, expected in listed.items():
        permission = PEOPLE_LISTS[purpose].permission
        extra = {"event_id": str(event.id)} if purpose == "event-coordinators" else {}
        params = {"for": purpose, **extra}
        # Without the page's permission, even with every other one, it is refused.
        others = GROUP_OPERATIONS.keys() - set(codes_with(permission))
        async with access.signed_in(await access.user(*others)) as request:
            response = await request("GET", PEOPLE, params=params)
            assert response.status_code == 403, purpose
        for code in codes_with(permission):
            viewer = await access.user(code)
            if purpose == "event-coordinators":
                async with access.signed_in(viewer) as request:
                    response = await request("GET", PEOPLE, params=params)
                    assert response.status_code == 404, "another person's event"
                event.created_by_user_id = viewer.id
                await access.session.commit()
            async with access.signed_in(viewer) as request:
                found = set()
                for user in everyone:
                    found |= await people(
                        request, purpose, search=user.username, **extra
                    )
                    assert not await people(
                        request, purpose, search=user.email, **extra
                    )
                assert found == {str(user.id) for user in expected}, (purpose, code)


async def test_people_lists_refuse_unknown_or_missing_purposes(access):  # noqa: F811
    async with access.signed_in(await access.user("audit.review")) as request:
        for params in ({}, {"for": "anything"}, {"search": "a"}):
            response = await request("GET", PEOPLE, params=params)
            assert response.status_code == 422, params
        response = await request("GET", PEOPLE, params={"for": "appoint-coordinator"})
        assert response.status_code == 403


async def test_people_with_the_same_name_are_told_apart(access):  # noqa: F811
    first, second = await access.user(), await access.user()
    name = f"Same {uuid.uuid4().hex}"
    for user in (first, second):
        user.profile.first_name, user.profile.last_name = name, None
    await access.session.commit()
    code = codes_with("coordinators.assignments.manage")[0]
    async with access.signed_in(await access.user(code)) as request:
        response = await request(
            "GET", PEOPLE, params={"for": "appoint-coordinator", "search": name}
        )
    assert {row["name"] for row in response.json()["data"]} == {
        f"{name} ({user.username})" for user in (first, second)
    }


async def test_organization_choices_need_only_the_page_permission(access):  # noqa: F811
    name = f"Choice {uuid.uuid4().hex}"
    await organization(access, name)
    for operation in (*OPTIONS_FOR_ALL, *OPTIONS_FOR_ASSIGNED):
        for code in codes_with(operation):
            wide = GROUP_OPERATIONS[code].intersection(OPTIONS_FOR_ALL)
            async with access.signed_in(await access.user(code)) as request:
                response = await request("GET", ORGANIZATIONS, params={"search": name})
            assert response.status_code == 200, code
            rows = response.json()["data"]
            assert len(rows) == (1 if wide else 0), code
            assert all(set(row) == {"id", "name", "logo_file_id"} for row in rows)


async def test_cluster_coordinators_see_only_their_members(access):  # noqa: F811
    org = await organization(access, f"Scope {uuid.uuid4()}")
    member, outsider = await access.user(), await access.user()
    access.session.add(
        OrganizationMembership(
            user_id=member.id, organization_id=org.id, status="ACTIVE", is_primary=True
        )
    )
    user = await coordinator(access, org)
    from app.modules.permissions.models import Permission
    from app.modules.roles.models import RolePermission

    role = await access.system_role("CLUSTER_COORDINATOR")
    code = await access.session.scalar(
        select(Permission).where(Permission.code == "accounts.view")
    )
    access.session.add(RolePermission(role_id=role.id, permission_id=code.id))
    await access.session.commit()
    async with access.signed_in(user) as request:
        listed = await request("GET", "/api/v1/users", params={"page_size": 100})
        assert [row["id"] for row in listed.json()["data"]] == [str(member.id)]
        for target, status in ((member, 200), (outsider, 404)):
            response = await request("GET", f"/api/v1/users/{target.id}")
            assert response.status_code == status


async def test_records_carry_names_and_document_details(access):  # noqa: F811
    applicant = await access.user()
    row = await application(access, applicant)
    [code] = codes_with("coordinators.applications.read_all")
    path = "/api/v1/admin/coordinator-applications"
    async with access.signed_in(await access.user(code)) as request:
        listed = await request(
            "GET", path, params={"applicant_user_id": str(applicant.id)}
        )
        opened = await request("GET", f"{path}/{row.id}")
    for record in (*listed.json()["data"], opened.json()["data"]):
        assert record["people"] == {str(applicant.id): "Access Check"}
        assert record["documents"] == {
            str(row.supporting_file_id): {
                "original_filename": "letter.pdf",
                "mime_type": "application/pdf",
                "size_bytes": 128,
            }
        }
    async with access.signed_in(applicant) as request:
        own = await request("GET", f"/api/v1/me/coordinator-applications/{row.id}")
    assert own.status_code == 200, own.text
    assert not own.json()["data"]["people"] and not own.json()["data"]["documents"]


async def test_custom_roles_view_reports_only_with_all_areas(access):  # noqa: F811
    analytics = "/api/v1/programme-reports/analytics"
    dates = {"date_from": "2026-01-01", "date_to": "2026-01-31"}
    everywhere = [
        next(code for code in codes_with(item) if code != "reports.view")
        for item in ("volunteers.read_all", "events.manage_all")
    ]
    for code in ("reports.view", everywhere[0], everywhere[1]):
        partial = {"reports.view", code}
        async with access.signed_in(await access.user(*partial)) as request:
            response = await request("GET", analytics, params=dates)
        assert response.status_code == 403, partial
    async with access.signed_in(
        await access.user("reports.view", *everywhere)
    ) as request:
        response = await request("GET", analytics, params=dates)
        assert response.status_code == 200, response.text
        # Viewing only: every review, submission and administrator report stays closed.
        for method, path in (
            ("GET", "/api/v1/admin/reports/overview"),
            ("GET", "/api/v1/admin/reports/submissions"),
            ("GET", "/api/v1/admin/reports/system"),
            ("GET", "/api/v1/admin/reports/yvia-period/list"),
        ):
            assert (await request(method, path)).status_code == 403, path
        response = await request(
            "POST",
            f"/api/v1/admin/reports/{uuid.uuid4()}/transition",
            json={"action": "RETURN", "comment": "Not allowed"},
        )
        assert response.status_code == 403, response.text
