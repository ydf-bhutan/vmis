"""Directory filters preserve scoped access and apply before pagination."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from sqlalchemy import select

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    OrganizationCoordinatorAssignment,
)
from app.modules.locations.models import Location
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import OrganizationMembership
from app.modules.portfolios.services.access import can_view_account
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.seeders.seed_bhutan_locations import seed as seed_geography
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def directory_workflow(files_api, monkeypatch):
    await seed_geography(files_api[1])
    async for workflow in flows.workflow.__wrapped__(files_api, monkeypatch):
        yield workflow


async def assign_coordinator(w, organization_id):
    role = await w["db"].scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    await assign_account_role(w["db"], w["users"]["applicant"], role)
    w["db"].add(
        OrganizationCoordinatorAssignment(
            user_id=w["users"]["applicant"],
            organization_id=uuid.UUID(organization_id),
            started_at=datetime.now(UTC) - timedelta(days=1),
            source="ADMIN_MANUAL",
            assigned_by_user_id=w["users"]["admin"],
        )
    )
    await w["db"].commit()


async def test_volunteer_filters_apply_to_scoped_results(directory_workflow):
    w = directory_workflow
    org = await flows.organization(w)
    other = await flows.organization(w, "Other school")
    await assign_coordinator(w, org["id"])
    db = w["db"]
    db.add_all(
        [
            OrganizationMembership(
                user_id=w["users"]["volunteer"],
                organization_id=uuid.UUID(org["id"]),
                status="ACTIVE",
            ),
            OrganizationMembership(
                user_id=w["users"]["other_volunteer"],
                organization_id=uuid.UUID(other["id"]),
                status="ACTIVE",
            ),
        ]
    )
    child = await db.scalar(
        select(Location).where(Location.parent_id == uuid.UUID(w["area"])).limit(1)
    )
    profile = await db.get(UserProfile, w["users"]["volunteer"])
    profile.country_id = uuid.UUID(w["country"])
    profile.location_id = child.id
    other_user = await db.get(User, w["users"]["other_volunteer"])
    other_user.status = UserStatus.SUSPENDED
    await db.commit()

    root = f"/coordinator/volunteers?country_id={w['country']}&location_id={w['area']}&account_status=ACTIVE"
    result = await flows.call(w, "GET", root, as_user="applicant")
    assert [row["user_id"] for row in result] == [str(w["users"]["volunteer"])]
    assert result[0]["verified_volunteer_hours"] == "0"
    assert result[0]["verified_coordinator_hours"] == "0.00"
    assert not await flows.call(
        w, "GET", root.replace("ACTIVE", "SUSPENDED"), as_user="applicant"
    )
    filtered = await flows.call(w, "GET", "/admin/volunteers?account_status=SUSPENDED")
    assert [row["user_id"] for row in filtered] == [str(w["users"]["other_volunteer"])]
    assert not await flows.call(w, "GET", "/admin/volunteers?search=%25")
    email = await db.get(User, w["users"]["volunteer"])
    results = await flows.call(w, "GET", f"/admin/volunteers?search={email.email}")
    assert [row["user_id"] for row in results] == [str(w["users"]["volunteer"])]
    await flows.call(
        w,
        "GET",
        f"/coordinator/volunteers?organization_id={other['id']}",
        as_user="applicant",
        expected=404,
    )
    await flows.call(w, "GET", "/admin/volunteers?account_status=INVALID", expected=422)
    response = await w["client"].get(
        "/api/v1/admin/volunteers?account_status=SUSPENDED&page_size=1&page=1",
        headers=w["headers"]["admin"],
    )
    assert response.status_code == 200
    assert response.json()["meta"]["total_items"] == 1
    assignment = await db.scalar(
        select(OrganizationCoordinatorAssignment).where(
            OrganizationCoordinatorAssignment.organization_id == uuid.UUID(org["id"])
        )
    )
    assignment.is_active = False
    assignment.ended_at = datetime.now(UTC)
    await db.commit()
    assert not await flows.call(
        w, "GET", "/coordinator/volunteers?account_status=ACTIVE", as_user="applicant"
    )


async def test_coordinator_status_combines_with_assignment_filters(directory_workflow):
    w = directory_workflow
    org = await flows.organization(w)
    await assign_coordinator(w, org["id"])
    user = await w["db"].get(User, w["users"]["applicant"])
    user.status = UserStatus.SUSPENDED
    await w["db"].commit()
    path = f"/admin/coordinators?assignment_type=ORGANIZATION&organization_id={org['id']}&active=true"
    result = await flows.call(w, "GET", path + "&account_status=SUSPENDED")
    assert [row["id"] for row in result] == [str(w["users"]["applicant"])]
    assert result[0]["verified_volunteer_hours"] == "0"
    assert result[0]["verified_coordinator_hours"] == "0.00"
    assert not await flows.call(w, "GET", path + "&account_status=ACTIVE")
    await flows.call(w, "GET", path + "&account_status=INVALID", expected=422)


async def test_volunteer_rows_name_affiliation_and_place(directory_workflow):
    w = directory_workflow
    db = w["db"]
    org = await flows.organization(w)
    second = await flows.organization(w, "Second school")
    volunteer = w["users"]["volunteer"]
    db.add_all(
        [
            OrganizationMembership(
                user_id=volunteer,
                organization_id=uuid.UUID(org["id"]),
                status="ACTIVE",
                is_primary=True,
            ),
            OrganizationMembership(
                user_id=volunteer,
                organization_id=uuid.UUID(second["id"]),
                status="ACTIVE",
                is_primary=False,
            ),
            OrganizationMembership(
                user_id=w["users"]["other_volunteer"],
                organization_id=uuid.UUID(org["id"]),
                status="PENDING",
            ),
        ]
    )
    area = await db.get(Location, uuid.UUID(w["area"]))
    child = await db.scalar(
        select(Location).where(Location.parent_id == area.id).limit(1)
    )
    profile = await db.get(UserProfile, volunteer)
    profile.country_id = uuid.UUID(w["country"])
    profile.location_id = child.id
    await db.commit()

    async def rows(query=""):
        result = await flows.call(w, "GET", f"/admin/volunteers{query}")
        return {row["user_id"]: row for row in result}

    listed = await rows()
    row = listed[str(volunteer)]
    assert row["organization_name"] == org["name"]
    assert row["location_name"] == f"{child.name}, {area.name}"
    assert listed[str(w["users"]["other_volunteer"])]["organization_name"] is None
    matched = await rows(f"?organization_id={second['id']}")
    assert matched[str(volunteer)]["organization_name"] == "Second school"

    profile.location_id = None
    await db.commit()
    country = (await rows())[str(volunteer)]["location_name"]
    assert country == "Bhutan"


async def test_coordinator_rows_list_matching_assignments(directory_workflow):
    w = directory_workflow
    db = w["db"]
    org = await flows.organization(w)
    second = await flows.organization(w, "Second school")
    await assign_coordinator(w, org["id"])
    applicant = w["users"]["applicant"]
    db.add_all(
        [
            AdministrativeAreaCoordinatorAssignment(
                user_id=applicant,
                administrative_area_id=uuid.UUID(w["area"]),
                started_at=datetime.now(UTC) - timedelta(days=3),
                source="ADMIN_MANUAL",
                assigned_by_user_id=w["users"]["admin"],
            ),
            OrganizationCoordinatorAssignment(
                user_id=applicant,
                organization_id=uuid.UUID(second["id"]),
                started_at=datetime.now(UTC) - timedelta(days=9),
                ended_at=datetime.now(UTC) - timedelta(days=5),
                is_active=False,
                source="ADMIN_MANUAL",
                assigned_by_user_id=w["users"]["admin"],
            ),
        ]
    )
    await db.commit()
    area = await db.get(Location, uuid.UUID(w["area"]))

    async def targets(query=""):
        (row,) = await flows.call(w, "GET", f"/admin/coordinators{query}")
        return [(a["assignment_type"], a["target_name"]) for a in row["assignments"]]

    cluster = ("ORGANIZATION", org["name"])
    dzongkhag = ("ADMINISTRATIVE_AREA", area.name)
    assert await targets() == [cluster, dzongkhag]
    assert await targets("?assignment_type=ORGANIZATION") == [cluster]
    assert await targets("?assignment_type=ADMINISTRATIVE_AREA") == [dzongkhag]
    assert await targets(f"?organization_id={org['id']}") == [cluster]
    assert await targets("?active=false") == [("ORGANIZATION", "Second school")]


async def test_profile_links_follow_the_viewers_access(directory_workflow):
    w = directory_workflow
    org = await flows.organization(w)
    await assign_coordinator(w, org["id"])
    volunteer, applicant = w["users"]["volunteer"], w["users"]["applicant"]
    w["db"].add(
        OrganizationMembership(
            user_id=volunteer, organization_id=uuid.UUID(org["id"]), status="ACTIVE"
        )
    )
    await w["db"].commit()
    account = await flows.call(w, "GET", f"/users/{volunteer}")
    assert account["can_view_volunteer_profile"] is True
    assert account["can_view_coordinator_profile"] is False
    account = await flows.call(w, "GET", f"/users/{applicant}")
    assert account["can_view_coordinator_profile"] is True
    portfolio = await flows.call(w, "GET", f"/admin/volunteers/{volunteer}/portfolio")
    assert portfolio["can_view_account"] is True
    portfolio = await flows.call(w, "GET", f"/admin/coordinators/{applicant}/portfolio")
    assert portfolio["can_view_account"] is True
    # A Cluster Coordinator can open the member, but has no account access.
    portfolio = await flows.call(
        w, "GET", f"/coordinator/volunteers/{volunteer}/portfolio", as_user="applicant"
    )
    assert portfolio["can_view_account"] is False


async def test_account_links_respect_dzongkhag_account_scope(directory_workflow):
    w = directory_workflow
    db = w["db"]
    area_id = uuid.UUID(w["area"])
    viewer, inside = w["users"]["applicant"], w["users"]["volunteer"]
    outside = w["users"]["other_volunteer"]
    role = await db.scalar(select(Role).where(Role.code == "DZONGKHAG_COORDINATOR"))
    await assign_account_role(db, viewer, role)
    db.add(
        AdministrativeAreaCoordinatorAssignment(
            user_id=viewer,
            administrative_area_id=area_id,
            started_at=datetime.now(UTC) - timedelta(days=1),
            source="ADMIN_MANUAL",
            assigned_by_user_id=w["users"]["admin"],
        )
    )
    (await db.get(UserProfile, inside)).location_id = area_id
    (await db.get(UserProfile, outside)).location_id = None
    await db.commit()

    def actor(*permissions):
        return WorkflowActor(viewer, frozenset(permissions), frozenset(), True)

    assert await can_view_account(db, actor("users.read"), inside)
    assert not await can_view_account(db, actor("users.read"), outside)
    assert not await can_view_account(db, actor(), inside)
