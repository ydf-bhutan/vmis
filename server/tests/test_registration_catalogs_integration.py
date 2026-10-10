"""Managed registration catalogs and relational geography on disposable PostgreSQL."""

import uuid

import pytest_asyncio
import test_onboarding_integration as flows
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.modules.locations.models import Country, Location, LocationType
from app.modules.permissions.models import Permission
from app.modules.volunteer_terms.models import VolunteerTerm
from app.modules.roles.models import Role, RolePermission
from app.modules.users.models import UserProfile

api = flows.api
files_api = flows.files_api
workflow = flows.workflow
pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def catalogs(workflow):
    w = workflow
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    for action in ("read", "create", "update", "deactivate"):
        permission = await w["db"].scalar(
            select(Permission).where(Permission.code == f"qualifications.{action}")
        )
        w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await w["db"].commit()
    return w


async def country_id(w, code):
    return str(await w["db"].scalar(select(Country.id).where(Country.iso2 == code)))


async def test_qualifications_require_permission_and_public_list_is_active_only(
    catalogs,
):
    w = catalogs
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
        w, "PATCH", "/me/profile", {"qualification_id": row["id"]}, as_user="volunteer"
    )
    assert profile["qualification"] == row["name"]
    assert profile["qualification_id"] == row["id"]
    await flows.call(
        w, "PATCH", path + f"/{row['id']}", {"name": "QA renamed qualification"}
    )
    assert (await flows.call(w, "GET", "/me/profile", as_user="volunteer"))[
        "qualification"
    ] == "QA renamed qualification"
    await flows.call(w, "PATCH", path + f"/{row['id']}/status", {"is_active": False})
    public = await flows.call(
        w, "GET", "/public/qualifications?page_size=100", as_user="anonymous"
    )
    assert row["id"] not in {item["id"] for item in public}
    assert (await flows.call(w, "GET", "/me/profile", as_user="volunteer"))[
        "qualification_id"
    ] == row["id"]
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"qualification_id": row["id"]},
        as_user="other_volunteer",
        expected=422,
    )
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"qualification": "Unmanaged invented qualification"},
        as_user="volunteer",
        expected=422,
    )


async def test_volunteer_terms_are_active_catalog_ids_and_labels_follow_admin_edits(
    workflow,
):
    w = workflow
    term = VolunteerTerm(name="QA managed duration", duration_years=2)
    inactive = VolunteerTerm(
        name="QA inactive duration", duration_years=1, is_active=False
    )
    w["db"].add_all([term, inactive])
    await w["db"].commit()
    public = await flows.call(
        w, "GET", "/public/volunteer-terms?page_size=100", as_user="anonymous"
    )
    assert str(term.id) in {item["id"] for item in public}
    assert str(inactive.id) not in {item["id"] for item in public}
    profile = await flows.call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"volunteer_term_id": str(term.id)},
        as_user="volunteer",
    )
    assert profile["volunteer_term_id"] == str(term.id)
    for payload in [
        {"volunteer_term_id": str(inactive.id)},
        {"volunteer_term_id": str(uuid.uuid4())},
        {"volunteer_term": "Invented duration"},
        {"volunteer_term_id": str(term.id), "volunteer_term": "Wrong name"},
    ]:
        await flows.call(
            w,
            "PATCH",
            "/me/volunteer-profile",
            payload,
            as_user="volunteer",
            expected=422,
        )
    term.name = "QA renamed managed duration"
    await w["db"].commit()
    assert (await flows.call(w, "GET", "/me/volunteer-profile", as_user="volunteer"))[
        "volunteer_term"
    ] == term.name


async def test_country_switch_clears_geography_and_rejects_country_location_mismatch(
    workflow,
):
    w = workflow
    bhutan = await country_id(w, "BT")
    india = await country_id(w, "IN")
    profile = await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"country_id": bhutan, "location_id": w["area"]},
        as_user="volunteer",
    )
    assert profile["country_id"] == bhutan
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"country_id": india, "location_id": w["area"]},
        as_user="volunteer",
        expected=422,
    )
    profile = await flows.call(
        w, "PATCH", "/me/profile", {"country_id": india}, as_user="volunteer"
    )
    assert profile["country_id"] == india
    assert profile["location_id"] is None
    assert (await w["db"].get(UserProfile, w["users"]["volunteer"])).dzongkhag is None
    # The database also prevents a bypass of service validation.
    try:
        async with w["db"].begin_nested():
            await w["db"].execute(
                update(UserProfile)
                .where(UserProfile.user_id == w["users"]["volunteer"])
                .values(location_id=uuid.UUID(w["area"]))
            )
    except IntegrityError as error:
        assert "fk_user_profiles_location_country" in str(error)
    else:
        raise AssertionError("Cross-country geography bypassed the database constraint")


async def test_public_organization_search_includes_descendants_and_legacy_unknowns(
    workflow,
):
    w = workflow
    bhutan, india = await country_id(w, "BT"), await country_id(w, "IN")
    district_org = await flows.organization(w, "QA catalog district organization")
    unknown = await flows.call(
        w,
        "POST",
        "/admin/organizations",
        {"name": "QA catalog unknown organization", "organization_type_id": w["type"]},
        expected=201,
    )
    child = await w["db"].scalar(
        select(Location)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(Location.parent_id == uuid.UUID(w["area"]), LocationType.code == "GEWOG")
        .limit(1)
    )
    if child is None:
        kind = await w["db"].scalar(
            select(LocationType).where(
                LocationType.country_id == uuid.UUID(bhutan),
                LocationType.code == "GEWOG",
            )
        )
        child = Location(
            name="QA child Gewog",
            country_id=uuid.UUID(bhutan),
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
        },
        expected=201,
    )
    foreign = await flows.call(
        w,
        "POST",
        "/admin/organizations",
        {
            "name": "QA catalog foreign organization",
            "organization_type_id": w["type"],
            "country_id": india,
        },
        expected=201,
    )
    assert district_org["country_id"] == bhutan
    path = f"/organizations?country_id={bhutan}&location_id={w['area']}&include_descendants=true&include_unlocated=true&page_size=100"
    records = await flows.call(w, "GET", path, as_user="anonymous")
    ids = {row["id"] for row in records}
    assert {district_org["id"], child_org["id"], unknown["id"]} <= ids
    assert foreign["id"] not in ids
    exact = await flows.call(
        w,
        "GET",
        f"/organizations?location_id={w['area']}&page_size=100",
        as_user="anonymous",
    )
    assert child_org["id"] not in {row["id"] for row in exact}
    await flows.call(
        w,
        "PATCH",
        f"/admin/organizations/{district_org['id']}",
        {"country_id": india},
        expected=422,
    )
    districts = await flows.call(
        w,
        "GET",
        f"/locations/areas?country_id={bhutan}&location_type_code=DZONGKHAG&page_size=100",
        as_user="anonymous",
    )
    assert w["area"] in {row["id"] for row in districts}
    assert all(row["country_id"] == bhutan for row in districts)


async def test_foreign_organization_identity_and_proposal_country_are_retained(
    workflow,
):
    w = workflow
    bhutan, india = await country_id(w, "BT"), await country_id(w, "IN")
    base = {
        "name": "QA same organization name",
        "organization_type_id": w["type"],
        "country_id": india,
    }
    first = await flows.call(w, "POST", "/admin/organizations", base, expected=201)
    await flows.call(w, "POST", "/admin/organizations", base, expected=409)
    second = await flows.call(
        w, "POST", "/admin/organizations", {**base, "country_id": bhutan}, expected=201
    )
    assert first["id"] != second["id"]
    request = await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "organization_name": "QA foreign proposal",
            "organization_type_id": w["type"],
            "country_id": india,
        },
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
    assert org["country_id"] == india
    assert org["location_id"] is None
