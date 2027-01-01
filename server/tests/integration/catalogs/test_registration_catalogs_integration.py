"""Managed registration catalogs and relational geography on disposable PostgreSQL."""

import uuid

from sqlalchemy import select

from app.modules.locations.models import Location, LocationType
from app.modules.organizations.models import Organization
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_qualifications_require_permission_and_public_list_is_active_only(
    workflow,
):
    w = workflow
    path = "/admin/qualifications"
    await flows.call(
        w, "POST", path, {"name": "Unauthorized"}, as_user="volunteer", expected=403
    )
    await flows.call(
        w, "POST", path, {"name": "Unauthorized"}, as_user="anonymous", expected=401
    )
    row = await flows.call(
        w, "POST", path, {"name": "QA professional qualification"}, expected=201
    )
    await flows.call(
        w, "POST", path, {"name": " qa PROFESSIONAL qualification "}, expected=409
    )
    public = await flows.call(
        w, "GET", "/public/qualifications?page_size=100", as_user="anonymous"
    )
    assert row["id"] in {item["id"] for item in public}
    assert not any("user_id" in item for item in public)
    profile = await flows.call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"qualification_id": row["id"]},
        as_user="volunteer",
    )
    assert profile["qualification"] == row["name"]
    assert profile["qualification_id"] == row["id"]
    await flows.call(
        w, "PATCH", path + f"/{row['id']}", {"name": "QA renamed qualification"}
    )
    assert (await flows.call(w, "GET", "/me/volunteer-profile", as_user="volunteer"))[
        "qualification"
    ] == "QA renamed qualification"
    await flows.call(w, "PATCH", path + f"/{row['id']}/status", {"is_active": False})
    public = await flows.call(
        w, "GET", "/public/qualifications?page_size=100", as_user="anonymous"
    )
    assert row["id"] not in {item["id"] for item in public}
    assert (await flows.call(w, "GET", "/me/volunteer-profile", as_user="volunteer"))[
        "qualification_id"
    ] == row["id"]
    await flows.call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"qualification_id": row["id"]},
        as_user="other_volunteer",
        expected=422,
    )
    await flows.call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"qualification": "Unmanaged invented qualification"},
        as_user="volunteer",
        expected=422,
    )


async def test_public_organization_search_includes_descendants_and_legacy_unknowns(
    workflow,
):
    w = workflow
    district_org = await flows.organization(w, "QA catalog district organization")
    # Administrators may leave the location empty.
    unknown = Organization(
        name="QA catalog unknown organization",
        organization_type_id=uuid.UUID(w["type"]),
    )
    w["db"].add(unknown)
    await w["db"].commit()
    child = await w["db"].scalar(
        select(Location)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(Location.parent_id == uuid.UUID(w["area"]), LocationType.code == "GEWOG")
        .limit(1)
    )
    if child is None:
        kind = await w["db"].scalar(
            select(LocationType).where(LocationType.code == "GEWOG")
        )
        child = Location(
            name="QA child Gewog",
            location_type_id=kind.id,
            parent_id=uuid.UUID(w["area"]),
        )
        w["db"].add(child)
        await w["db"].commit()
    child_org = await flows.call(
        w,
        "POST",
        "/admin/organizations",
        {
            "name": "QA catalog descendant organization",
            "organization_type_id": w["type"],
            "location_id": str(child.id),
            "registration_status": "NOT_REGISTERED",
        },
        expected=201,
    )
    elsewhere = await flows.organization(
        w, "QA catalog organization elsewhere", location_id=w["other_area"]
    )
    path = f"/organizations?location_id={w['area']}&include_descendants=true&include_unlocated=true&page_size=100"
    records = await flows.call(w, "GET", path, as_user="anonymous")
    ids = {row["id"] for row in records}
    assert {district_org["id"], child_org["id"], str(unknown.id)} <= ids
    assert elsewhere["id"] not in ids
    exact = await flows.call(
        w,
        "GET",
        f"/organizations?location_id={w['area']}&page_size=100",
        as_user="anonymous",
    )
    assert child_org["id"] not in {row["id"] for row in exact}
    districts = await flows.call(
        w,
        "GET",
        "/locations/areas?location_type_code=DZONGKHAG&page_size=100",
        as_user="anonymous",
    )
    assert w["area"] in {row["id"] for row in districts}
    assert all(row["parent_id"] is None for row in districts)


async def test_organization_identity_includes_its_location(workflow):
    w = workflow
    base = {
        "name": "QA same organization name",
        "organization_type_id": w["type"],
        "location_id": w["area"],
        "registration_status": "NOT_REGISTERED",
    }
    path = "/admin/organizations"
    first = await flows.call(w, "POST", path, base, expected=201)
    await flows.call(w, "POST", path, base, expected=409)
    second = await flows.call(
        w, "POST", path, {**base, "location_id": w["other_area"]}, expected=201
    )
    assert first["id"] != second["id"]


async def test_proposal_needs_a_location_and_keeps_it_when_approved(workflow):
    w = workflow
    path = "/organization-registration-requests"
    body = {
        "organization_name": "QA proposal",
        "organization_type_id": w["type"],
        "registration_status": "NOT_REGISTERED",
    }
    await flows.call(w, "POST", path, body, as_user="applicant", expected=422)
    request = await flows.call(
        w,
        "POST",
        path,
        {**body, "location_id": w["other_area"]},
        as_user="applicant",
        expected=201,
    )
    approved = await flows.call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{request['id']}/approve",
        {},
    )
    org = await flows.call(
        w, "GET", f"/admin/organizations/{approved['approved_organization_id']}"
    )
    assert org["location_id"] == w["other_area"]
