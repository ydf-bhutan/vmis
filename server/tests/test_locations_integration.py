"""Real PostgreSQL/API tests; each test rolls back an outer transaction."""

import asyncio
import json
import os
import re
import uuid
from functools import lru_cache
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import delete, event, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import configure_mappers

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token, hash_password
from app.modules.locations.models import Country, Location, LocationType
from app.modules.locations.schemas.country import CountryCreate
from app.modules.locations.schemas.location import LocationCreate
from app.modules.locations.schemas.location_type import LocationTypeCreate
from app.modules.locations.services import (
    country_service,
    location_service,
    location_type_service,
)
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus
from app.seeders.location_permissions import LOCATION_PERMISSIONS
from app.seeders.seed_bhutan_locations import seed as seed_bhutan
from app.seeders.seed_countries import seed as seed_countries
from app.seeders.seed_rbac import seed as seed_rbac

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not TEST_URL,
        reason="Set TEST_DATABASE_URL to a migrated disposable PostgreSQL database",
    ),
]
PUBLIC = "/api/v1/locations"
ADMIN = "/api/v1/admin/locations"


@lru_cache
def password_hash():
    return hash_password("location-test-password-123")


@pytest_asyncio.fixture
async def api():
    assert TEST_URL
    database_name = make_url(TEST_URL).database or ""
    assert "validation" in database_name or "test" in database_name, (
        "Only use a disposable test database"
    )
    engine = create_async_engine(TEST_URL)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            permissions = {}
            for code, (name, description) in LOCATION_PERMISSIONS.items():
                permission = await session.scalar(
                    select(Permission).where(Permission.code == code)
                )
                if permission is None:
                    permission = Permission(
                        code=code,
                        name=name,
                        description=description,
                        module="locations",
                    )
                    session.add(permission)
                    await session.flush()
                permissions[code] = permission
            role = Role(code="TEST_LOCATION_MANAGER", name="Test location manager")
            admin = User(
                email="location-admin@example.com",
                username="location-admin",
                password_hash=password_hash(),
                status=UserStatus.ACTIVE,
            )
            ordinary = User(
                email="location-user@example.com",
                username="location-user",
                password_hash=password_hash(),
                status=UserStatus.ACTIVE,
            )
            session.add_all([role, admin, ordinary])
            await session.flush()
            session.add(UserRole(user_id=admin.id, role_id=role.id))
            for p in permissions.values():
                session.add(RolePermission(role_id=role.id, permission_id=p.id))
            await session.commit()

            async def database():
                yield session

            app.dependency_overrides[get_db] = database
            headers = {
                "Authorization": "Bearer "
                + create_access_token(admin.id, get_settings())
            }
            ordinary_headers = {
                "Authorization": "Bearer "
                + create_access_token(ordinary.id, get_settings())
            }
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver"
            ) as client:
                yield client, session, headers, ordinary_headers, permissions
            app.dependency_overrides.clear()
        await transaction.rollback()
    await engine.dispose()


async def request_ok(api, method, url, body=None, status=200, *, auth=True):
    response = await api[0].request(
        method, url, json=body, headers=api[2] if auth else {}
    )
    assert response.status_code == status, response.text
    assert response.json()["success"] is True
    return response.json()["data"]


async def country(api, iso2="ZZ", iso3="ZZZ", **kwargs):
    return await request_ok(
        api,
        "POST",
        ADMIN + "/countries",
        {"iso2": iso2, "iso3": iso3, "name": "Test Country", **kwargs},
        201,
    )


async def location_type(api, country_id, code, level, **kwargs):
    return await request_ok(
        api,
        "POST",
        ADMIN + "/types",
        {
            "country_id": country_id,
            "code": code,
            "name": code.title(),
            "category": "ADMINISTRATIVE",
            "level_order": level,
            **kwargs,
        },
        201,
    )


async def area(api, country_id, type_id, name, parent_id=None, **kwargs):
    return await request_ok(
        api,
        "POST",
        ADMIN,
        {
            "country_id": country_id,
            "location_type_id": type_id,
            "name": name,
            "parent_id": parent_id,
            **kwargs,
        },
        201,
    )


async def graph(api):
    c = await country(api)
    root_type = await location_type(api, c["id"], "REGION", 10)
    child_type = await location_type(api, c["id"], "DISTRICT", 20)
    leaf_type = await location_type(api, c["id"], "LOCALITY", 30)
    for p, ch in [(root_type, child_type), (child_type, leaf_type)]:
        await request_ok(
            api,
            "POST",
            ADMIN + "/parent-rules",
            {"parent_type_id": p["id"], "child_type_id": ch["id"]},
            201,
        )
    root = await area(api, c["id"], root_type["id"], "Test Root")
    child = await area(api, c["id"], child_type["id"], "Test Child", root["id"])
    leaf = await area(api, c["id"], leaf_type["id"], "Test Village", child["id"])
    return c, root_type, child_type, leaf_type, root, child, leaf


async def test_delete_unused_records_is_permanent_and_audited(api):
    from app.modules.onboarding.models import AuditLog

    c, rt, ct, lt, root, child, leaf = await graph(api)
    for row in (leaf, child, root):
        await request_ok(api, "DELETE", ADMIN + f"/{row['id']}")
        assert (
            await api[0].get(ADMIN + f"/{row['id']}", headers=api[2])
        ).status_code == 404
        audit = await api[1].scalar(
            select(AuditLog).where(
                AuditLog.entity_id == uuid.UUID(row["id"]),
                AuditLog.action == "LOCATION_DELETED",
            )
        )
        assert audit.actor_user_id is not None
        assert audit.changes["before"]["name"] == row["name"]
        assert audit.changes["after"] is None
    for parent, child_type in ((rt, ct), (ct, lt)):
        await request_ok(
            api, "DELETE", ADMIN + f"/parent-rules/{parent['id']}/{child_type['id']}"
        )
    for row in (lt, ct, rt):
        await request_ok(api, "DELETE", ADMIN + f"/types/{row['id']}")
        assert await api[1].get(LocationType, uuid.UUID(row["id"])) is None
    await request_ok(api, "DELETE", ADMIN + f"/countries/{c['id']}")
    assert await api[1].get(Country, uuid.UUID(c["id"])) is None
    assert await api[1].scalar(
        select(AuditLog.id).where(
            AuditLog.entity_id == uuid.UUID(c["id"]),
            AuditLog.action == "COUNTRY_DELETED",
        )
    )


async def test_delete_blocks_inactive_children_types_rules_and_historical_assignments(
    api,
):
    from datetime import UTC, datetime

    from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment
    from app.modules.onboarding.models import AuditLog

    c, _rt, _ct, lt, root, child, leaf = await graph(api)
    await request_ok(api, "POST", ADMIN + f"/{root['id']}/deactivate?cascade=true")
    for path, dependency in (
        (f"/{child['id']}", "child locations"),
        (f"/types/{lt['id']}", "locations"),
        (f"/countries/{c['id']}", "location types"),
    ):
        response = await api[0].delete(ADMIN + path, headers=api[2])
        assert response.status_code == 409 and dependency in response.json()["detail"]
    # Even an ended assignment is historical data; deletion must retain its FK.
    assignment = AdministrativeAreaCoordinatorAssignment(
        administrative_area_id=uuid.UUID(leaf["id"]),
        user_id=None,
        started_at=datetime.now(UTC),
        ended_at=datetime.now(UTC),
        is_active=False,
        is_primary=False,
        source="ADMIN_MANUAL",
    )
    api[1].add(assignment)
    await api[1].commit()
    response = await api[0].delete(ADMIN + f"/{leaf['id']}", headers=api[2])
    assert response.status_code == 409 and "assignments" in response.json()["detail"]
    assert (
        await api[1].scalar(
            select(AuditLog.id).where(
                AuditLog.entity_id == uuid.UUID(leaf["id"]),
                AuditLog.action == "LOCATION_DELETED",
            )
        )
        is None
    )


async def test_delete_unused_type_still_requires_removing_parent_rules(api):
    c = await country(api)
    parent = await location_type(api, c["id"], "ROOT", 10)
    child = await location_type(api, c["id"], "CHILD", 20)
    await request_ok(
        api,
        "POST",
        ADMIN + "/parent-rules",
        {"parent_type_id": parent["id"], "child_type_id": child["id"]},
        201,
    )
    response = await api[0].delete(ADMIN + f"/types/{child['id']}", headers=api[2])
    assert response.status_code == 409 and "parent rules" in response.json()["detail"]


@pytest.mark.parametrize("resource", ["countries", "types", "areas"])
async def test_delete_missing_or_disabled_permission(api, resource):
    path = ADMIN + ("" if resource == "areas" else f"/{resource}") + f"/{uuid.uuid4()}"
    response = await api[0].delete(path, headers=api[2])
    assert response.status_code == 404
    permission = api[4][f"locations.{resource}.delete"]
    permission.is_active = False
    await api[1].commit()
    assert (await api[0].delete(path, headers=api[2])).status_code == 403


async def test_bhutan_rejects_extra_types_root_gewogs_and_skipped_levels(api):
    country_id = await api[1].scalar(select(Country.id).where(Country.iso2 == "BT"))
    type_ids = dict(
        (
            await api[1].execute(
                select(LocationType.code, LocationType.id).where(
                    LocationType.country_id == country_id
                )
            )
        ).all()
    )
    root_id = await api[1].scalar(
        select(Location.id).where(
            Location.country_id == country_id,
            Location.location_type_id == type_ids["DZONGKHAG"],
        )
    )
    for code in ("VILLAGE", "THROMDE", "CUSTOM"):
        response = await api[0].post(
            ADMIN + "/types",
            headers=api[2],
            json={
                "country_id": str(country_id),
                "code": code,
                "name": code,
                "category": "LOCALITY",
                "level_order": 40,
            },
        )
        assert response.status_code == 409
    response = await api[0].post(
        ADMIN,
        headers=api[2],
        json={
            "country_id": str(country_id),
            "location_type_id": str(type_ids["GEWOG"]),
            "name": "Invalid root Gewog",
        },
    )
    assert response.status_code == 409
    response = await api[0].post(
        ADMIN,
        headers=api[2],
        json={
            "country_id": str(country_id),
            "location_type_id": str(type_ids["CHIWOG"]),
            "parent_id": str(root_id),
            "name": "Skipped Gewog",
        },
    )
    assert response.status_code == 409
    response = await api[0].post(
        ADMIN + "/parent-rules",
        headers=api[2],
        json={
            "parent_type_id": str(type_ids["DZONGKHAG"]),
            "child_type_id": str(type_ids["CHIWOG"]),
        },
    )
    assert response.status_code == 409


async def test_normalization_refuses_to_drop_referenced_village_and_rolls_back(api):
    from fastapi import HTTPException

    from app.modules.users.models import UserProfile

    bt = await api[1].scalar(select(Country).where(Country.iso2 == "BT"))
    gewog_type = await api[1].scalar(
        select(LocationType).where(
            LocationType.country_id == bt.id, LocationType.code == "GEWOG"
        )
    )
    gewog = await api[1].scalar(
        select(Location).where(Location.location_type_id == gewog_type.id)
    )
    village_type = LocationType(
        country_id=bt.id,
        code="VILLAGE",
        name="Legacy Village",
        category="LOCALITY",
        level_order=40,
    )
    api[1].add(village_type)
    await api[1].flush()
    village = Location(
        country_id=bt.id,
        location_type_id=village_type.id,
        parent_id=gewog.id,
        name="Referenced legacy village",
    )
    api[1].add(village)
    await api[1].flush()
    user = await api[1].scalar(
        select(User).where(User.email == "location-user@example.com")
    )
    api[1].add(UserProfile(user_id=user.id, country_id=bt.id, location_id=village.id))
    await api[1].commit()
    village_id, type_id = village.id, village_type.id
    with pytest.raises(HTTPException) as error:
        await seed_bhutan(api[1])
    assert error.value.status_code == 409 and "user profiles" in error.value.detail
    assert await api[1].get(Location, village_id) is not None
    assert await api[1].get(LocationType, type_id) is not None


async def test_country_crud_and_duplicate_iso(api):
    c = await country(api, iso2=" zz ", iso3=" zzz ")
    assert c["iso2"] == "ZZ"
    response = await api[0].post(
        ADMIN + "/countries",
        headers=api[2],
        json={"iso2": "ZZ", "iso3": "ZYX", "name": "Duplicate"},
    )
    assert response.status_code == 409
    response = await api[0].post(
        ADMIN + "/countries",
        headers=api[2],
        json={"iso2": "ZX", "iso3": "ZZZ", "name": "Duplicate"},
    )
    assert response.status_code == 409
    c = await request_ok(
        api,
        "PATCH",
        ADMIN + "/countries/" + c["id"],
        {"name": "Renamed", "official_name": None},
    )
    assert c["name"] == "Renamed"
    await request_ok(api, "POST", ADMIN + "/countries/" + c["id"] + "/deactivate")
    assert (await api[0].get(PUBLIC + "/countries/" + c["id"])).status_code == 404
    await request_ok(api, "POST", ADMIN + "/countries/" + c["id"] + "/activate")
    await request_ok(api, "GET", PUBLIC + "/countries/" + c["id"], auth=False)


async def test_type_crud_duplicate_and_same_level_allowed(api):
    c = await country(api)
    t = await location_type(api, c["id"], "STATE", 10)
    await location_type(api, c["id"], "TERRITORY", 10)
    r = await api[0].post(
        ADMIN + "/types",
        headers=api[2],
        json={
            "country_id": c["id"],
            "code": "state",
            "name": "State",
            "category": "OTHER",
            "level_order": 10,
        },
    )
    assert r.status_code == 409
    t = await request_ok(api, "PATCH", ADMIN + "/types/" + t["id"], {"name": "Updated"})
    assert t["name"] == "Updated"
    await request_ok(api, "POST", ADMIN + "/types/" + t["id"] + "/deactivate")
    await request_ok(api, "POST", ADMIN + "/types/" + t["id"] + "/activate")
    other = await country(api, "ZY", "ZYY")
    await location_type(api, other["id"], "STATE", 10)


@pytest.mark.parametrize(
    "case", ["cross_country", "same_type", "reversed", "duplicate"]
)
async def test_invalid_parent_rules(api, case):
    _c, rt, ct, _lt, _root, _child, _leaf = await graph(api)
    if case == "cross_country":
        other = await country(api, "ZY", "ZYY")
        ct = await location_type(api, other["id"], "OTHER", 20)
    if case == "same_type":
        ct = rt
    if case == "reversed":
        rt, ct = ct, rt
    r = await api[0].post(
        ADMIN + "/parent-rules",
        headers=api[2],
        json={"parent_type_id": rt["id"], "child_type_id": ct["id"]},
    )
    assert r.status_code == 409


async def test_rules_cannot_invalidate_existing_data(api):
    c, rt, ct, _lt, _root, _child, _leaf = await graph(api)
    assert (
        await api[0].delete(
            ADMIN + f"/parent-rules/{rt['id']}/{ct['id']}", headers=api[2]
        )
    ).status_code == 409
    assert (
        await api[0].patch(
            ADMIN + "/types/" + rt["id"], headers=api[2], json={"level_order": 40}
        )
    ).status_code == 409
    unused = await location_type(api, c["id"], "OTHER", 40)
    await request_ok(
        api,
        "POST",
        ADMIN + "/parent-rules",
        {"parent_type_id": rt["id"], "child_type_id": unused["id"]},
        201,
    )
    await request_ok(api, "DELETE", ADMIN + f"/parent-rules/{rt['id']}/{unused['id']}")


@pytest.mark.parametrize(
    "case",
    [
        "cross_country_parent",
        "cross_country_type",
        "unsupported",
        "inactive_parent",
        "inactive_type",
        "inactive_country",
        "duplicate",
        "invalid_root",
    ],
)
async def test_invalid_area_creation(api, case):
    c, _rt, ct, lt, root, _child, _leaf = await graph(api)
    body = {
        "country_id": c["id"],
        "location_type_id": ct["id"],
        "parent_id": root["id"],
        "name": "Another child",
    }
    if case.startswith("cross_country"):
        other = await country(api, "ZY", "ZYY")
        other_type = await location_type(api, other["id"], "OTHER", 10)
        if case == "cross_country_parent":
            other_root = await area(api, other["id"], other_type["id"], "Other root")
            body["parent_id"] = other_root["id"]
        else:
            body["location_type_id"] = other_type["id"]
    if case == "unsupported":
        body["location_type_id"] = lt["id"]
    if case == "inactive_parent":
        await request_ok(
            api, "POST", ADMIN + "/" + root["id"] + "/deactivate?cascade=true"
        )
    if case == "inactive_type":
        inactive = await location_type(api, c["id"], "INACTIVE", 40, is_active=False)
        body.update(location_type_id=inactive["id"], parent_id=None)
    if case == "inactive_country":
        other = await country(api, "ZY", "ZYY")
        other_type = await location_type(api, other["id"], "STATE", 10)
        await request_ok(
            api, "POST", ADMIN + "/countries/" + other["id"] + "/deactivate"
        )
        body.update(
            country_id=other["id"], location_type_id=other_type["id"], parent_id=None
        )
    if case == "duplicate":
        body["name"] = "  TEST CHILD  "
    if case == "invalid_root":
        body["parent_id"] = None
    assert (await api[0].post(ADMIN, headers=api[2], json=body)).status_code == 409


async def test_duplicate_roots_and_same_name_under_different_parent(api):
    c, rt, ct, lt, _root, _child, _leaf = await graph(api)
    assert (
        await api[0].post(
            ADMIN,
            headers=api[2],
            json={
                "country_id": c["id"],
                "location_type_id": rt["id"],
                "name": "test root",
            },
        )
    ).status_code == 409
    second = await area(api, c["id"], rt["id"], "Second root")
    second_child = await area(api, c["id"], ct["id"], "Test Child", second["id"])
    await area(api, c["id"], lt["id"], "Test Village", second_child["id"])


async def test_move_update_path_and_cycle(api):
    c, rt, _ct, _lt, root, child, leaf = await graph(api)
    for target, parent in [(root, leaf), (child, leaf), (root, root)]:
        r = await api[0].post(
            ADMIN + "/" + target["id"] + "/move",
            headers=api[2],
            json={"parent_id": parent["id"]},
        )
        assert r.status_code == 409
    second = await area(api, c["id"], rt["id"], "Second root")
    moved = await request_ok(
        api, "POST", ADMIN + "/" + child["id"] + "/move", {"parent_id": second["id"]}
    )
    assert moved["parent_id"] == second["id"]
    updated = await request_ok(
        api,
        "PATCH",
        ADMIN + "/" + leaf["id"],
        {"name": "Renamed village", "latitude": "27.123456", "longitude": "89.654321"},
    )
    assert updated["name"] == "Renamed village"
    path = await request_ok(api, "GET", PUBLIC + "/" + leaf["id"] + "/path", auth=False)
    assert [r["id"] for r in path["locations"]] == [
        second["id"],
        child["id"],
        leaf["id"],
    ]


async def test_lifecycle_and_visibility(api):
    c, _rt, ct, _lt, root, child, leaf = await graph(api)
    for url in [
        ADMIN + "/" + root["id"] + "/deactivate",
        ADMIN + "/types/" + ct["id"] + "/deactivate",
        ADMIN + "/countries/" + c["id"] + "/deactivate",
    ]:
        assert (await api[0].post(url, headers=api[2])).status_code == 409
    await request_ok(api, "POST", ADMIN + "/" + leaf["id"] + "/deactivate")
    assert (await api[0].get(PUBLIC + "/" + leaf["id"] + "/path")).status_code == 404
    await request_ok(api, "POST", ADMIN + "/" + leaf["id"] + "/activate")
    await request_ok(api, "POST", ADMIN + "/" + root["id"] + "/deactivate?cascade=true")
    for node in [child, leaf]:
        assert (
            await api[0].post(ADMIN + "/" + node["id"] + "/activate", headers=api[2])
        ).status_code == 409
    for node in [root, child, leaf]:
        await request_ok(api, "POST", ADMIN + "/" + node["id"] + "/activate")


async def test_public_lookup_search_pagination_filters(api):
    c, _rt, _ct, _lt, root, child, leaf = await graph(api)
    hierarchy = await request_ok(
        api, "GET", PUBLIC + f"/countries/{c['id']}/hierarchy", auth=False
    )
    assert len(hierarchy["types"]) == 3 and len(hierarchy["parent_rules"]) == 2
    roots = await request_ok(
        api, "GET", PUBLIC + f"/roots?country_id={c['id']}", auth=False
    )
    assert [r["id"] for r in roots] == [root["id"]]
    children = await request_ok(
        api,
        "GET",
        PUBLIC + f"/{root['id']}/children?location_type_code=district",
        auth=False,
    )
    assert children[0]["id"] == child["id"]
    results = await request_ok(
        api,
        "GET",
        PUBLIC + f"/search?q=VILLAGE&country_id={c['id']}&limit=1",
        auth=False,
    )
    assert results[0]["id"] == leaf["id"]
    assert (
        await request_ok(
            api, "GET", PUBLIC + f"/search?q=%25&country_id={c['id']}", auth=False
        )
        == []
    )
    r = await api[0].get(
        ADMIN + f"?country_id={c['id']}&page_size=1&page=2&sort=-name", headers=api[2]
    )
    assert r.json()["meta"]["total_items"] == 3 and len(r.json()["data"]) == 1
    for url in [
        PUBLIC + "/countries?page_size=101",
        PUBLIC + "/search?q=x&limit=101",
        ADMIN + f"/tree?country_id={c['id']}&max_depth=11",
    ]:
        assert (await api[0].get(url, headers=api[2])).status_code == 422


async def test_bounded_tree_and_no_per_node_queries(api):
    c, _rt, _ct, _lt, root, child, leaf = await graph(api)
    descendants = await request_ok(
        api, "GET", ADMIN + f"/{root['id']}/descendants?max_depth=1"
    )
    assert [r["id"] for r in descendants] == [child["id"]]
    counts = []

    def observe(*args):
        counts.append(args[2])

    bind = api[1].bind
    event.listen(bind.engine.sync_engine, "before_cursor_execute", observe)
    try:
        result = await request_ok(
            api, "GET", ADMIN + f"/tree?country_id={c['id']}&max_depth=2"
        )
    finally:
        event.remove(bind.engine.sync_engine, "before_cursor_execute", observe)
    assert result[0]["children"][0]["children"][0]["id"] == leaf["id"]
    assert len(counts) <= 7


async def test_tree_node_limit(api):
    c = await country(api)
    rt = await location_type(api, c["id"], "ROOT", 10)
    api[1].add_all(
        [
            Location(
                country_id=uuid.UUID(c["id"]),
                location_type_id=uuid.UUID(rt["id"]),
                name=f"Test node {i}",
            )
            for i in range(1001)
        ]
    )
    await api[1].commit()
    assert (
        await api[0].get(ADMIN + f"/tree?country_id={c['id']}", headers=api[2])
    ).status_code == 409


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("POST", "/countries", {"iso2": "ZZ", "iso3": "ZZZ", "name": "Forbidden"}),
        ("POST", "/types", {}),
        ("POST", "", {}),
        ("GET", "", None),
        ("GET", "/parent-rules", None),
    ],
)
async def test_admin_authentication_authorization(api, method, path, body):
    assert (await api[0].request(method, ADMIN + path, json=body)).status_code == 401
    assert (
        await api[0].request(method, ADMIN + path, json=body, headers=api[3])
    ).status_code == 403


async def test_disabled_permission_revoked_and_inactive_read_separate(api):
    c = await country(api)
    await request_ok(api, "POST", ADMIN + "/countries/" + c["id"] + "/deactivate")
    api[4]["locations.read_inactive"].is_active = False
    await api[1].commit()
    for url in [
        ADMIN + "/countries?include_inactive=true",
        ADMIN + "/countries/" + c["id"],
    ]:
        assert (await api[0].get(url, headers=api[2])).status_code == 403
    api[4]["locations.countries.create"].is_active = False
    await api[1].commit()
    assert (
        await api[0].post(
            ADMIN + "/countries",
            headers=api[2],
            json={"iso2": "ZY", "iso3": "ZYY", "name": "Forbidden"},
        )
    ).status_code == 403


async def test_real_login_preserves_token_and_cookie_contract(api):
    response = await api[0].post(
        "/api/v1/auth/login",
        headers={"Origin": "http://localhost:3000"},
        json={
            "email": "location-admin@example.com",
            "password": "location-test-password-123",
        },
    )
    assert response.status_code == 200, response.text
    assert "HttpOnly" in response.headers["set-cookie"]
    token = response.json()["data"]["access_token"]
    response = await api[0].get(ADMIN, headers={"Authorization": "Bearer " + token})
    assert response.status_code == 200


async def test_seeders_idempotent_and_preserve_admin_edits(api):
    await seed_countries(api[1])
    bt = await api[1].scalar(select(Country).where(Country.iso2 == "BT"))
    bt.official_name = "Administrator edited official name"
    await api[1].commit()
    await seed_bhutan(api[1])
    first_rows = list(
        (
            await api[1].scalars(select(Location).where(Location.country_id == bt.id))
        ).all()
    )
    ids = {r.id for r in first_rows}
    leaf = next(r for r in first_rows if r.code == "BT-C-01-001-002")
    response = await api[0].get(f"{PUBLIC}/{leaf.id}/path")
    assert response.status_code == 200
    assert [r["code"] for r in response.json()["data"]["locations"]] == [
        "01",
        "BT-G-01-001",
        "BT-C-01-001-002",
    ]
    edited = next(r for r in first_rows if r.code == "BT-C-01-001-001")
    edited.name = "Administrator edited Chiwog display name"
    edited.is_active = False
    await api[1].commit()
    second = await seed_bhutan(api[1])
    assert (
        second["dzongkhags"]["created"]
        == second["types"]["created"]
        == second["rules"]["created"]
        == 0
    )
    assert bt.official_name == "Administrator edited official name"
    assert second["gewogs"]["created"] == second["chiwogs"]["created"] == 0
    assert edited.name == "Administrator edited Chiwog display name"
    assert edited.is_active is False
    assert {
        r.id
        for r in (
            await api[1].scalars(select(Location).where(Location.country_id == bt.id))
        ).all()
    } == ids
    for code, expected in (("GEWOG", 205), ("CHIWOG", 1044)):
        assert (
            await api[1].scalar(
                select(func.count())
                .select_from(Location)
                .join(LocationType, LocationType.id == Location.location_type_id)
                .where(Location.country_id == bt.id, LocationType.code == code)
            )
            == expected
        )
    assert await api[1].scalar(select(func.count()).select_from(Country)) == 249
    dt = await api[1].scalar(
        select(LocationType).where(
            LocationType.country_id == bt.id, LocationType.code == "DZONGKHAG"
        )
    )
    assert (
        await api[1].scalar(
            select(func.count())
            .select_from(Location)
            .where(Location.location_type_id == dt.id)
        )
        == 20
    )
    assert (
        await api[1].scalar(
            select(func.count())
            .select_from(Location)
            .where(Location.location_type_id == dt.id, Location.parent_id.is_not(None))
        )
        == 0
    )


async def test_rbac_seeder_grants_existing_admin_role(api, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "rbac-validation@example.com")
    monkeypatch.setenv("ADMIN_USERNAME", "rbac-validation")
    monkeypatch.setenv("ADMIN_PASSWORD", "rbac-validation-password-123")
    monkeypatch.setenv("ADMIN_FIRST_NAME", "Validation")
    monkeypatch.setenv("ADMIN_LAST_NAME", "Admin")
    get_settings.cache_clear()
    try:
        await seed_rbac(api[1])
        before = await api[1].scalar(select(func.count()).select_from(RolePermission))
        await seed_rbac(api[1])
        assert (
            await api[1].scalar(select(func.count()).select_from(RolePermission))
            == before
        )
        codes = set(
            (
                await api[1].scalars(
                    select(Permission.code)
                    .join(RolePermission, RolePermission.permission_id == Permission.id)
                    .join(Role, Role.id == RolePermission.role_id)
                    .where(Role.code == "ADMIN", Permission.module == "locations")
                )
            ).all()
        )
        assert codes == set(LOCATION_PERMISSIONS)
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    "case",
    [
        "cross_country_type",
        "cross_country_parent",
        "latitude",
        "duplicate",
        "restrict_delete",
    ],
)
async def test_database_constraints_without_service(api, case):
    c, _rt, ct, _lt, root, _child, _leaf = await graph(api)
    other = await country(api, "ZY", "ZYY")
    other_type = await location_type(api, other["id"], "OTHER", 10)
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        async with api[1].begin_nested():
            if case == "restrict_delete":
                await api[1].execute(
                    text("DELETE FROM countries WHERE id=:id"),
                    {"id": uuid.UUID(c["id"])},
                )
            else:
                data = {
                    "country_id": uuid.UUID(c["id"]),
                    "location_type_id": uuid.UUID(ct["id"]),
                    "parent_id": uuid.UUID(root["id"]),
                    "name": "Unique direct row",
                }
                if case == "cross_country_type":
                    data["location_type_id"] = uuid.UUID(other_type["id"])
                if case == "cross_country_parent":
                    data["country_id"] = uuid.UUID(other["id"])
                    data["location_type_id"] = uuid.UUID(other_type["id"])
                if case == "latitude":
                    data["latitude"] = 91
                if case == "duplicate":
                    data["name"] = " TEST CHILD "
                api[1].add(Location(**data))
                await api[1].flush()


async def test_openapi_and_registered_models(api):
    configure_mappers()
    spec = app.openapi()
    assert ADMIN + "/tree" in spec["paths"]
    assert "delete" in spec["paths"][ADMIN + "/{location_id}"]
    assert "delete" in spec["paths"][ADMIN + "/countries/{country_id}"]
    assert "delete" in spec["paths"][ADMIN + "/types/{type_id}"]
    assert "CountryCreate" in spec["components"]["schemas"]


async def test_every_admin_route_requires_backend_permission(api):
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith(ADMIN):
            continue
        resolved = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
        for method, operation in operations.items():
            if method not in {"get", "post", "patch", "delete"}:
                continue
            assert operation.get("security"), (method, path)
            for headers, expected in [({}, 401), (api[3], 403)]:
                response = await api[0].request(
                    method,
                    resolved,
                    headers=headers,
                    json={} if method in {"post", "patch"} else None,
                    params={"country_id": str(uuid.uuid4())},
                )
                assert response.status_code == expected, (method, path, response.text)


async def test_first_rule_cannot_invalidate_unconfigured_edges(api):
    c = await country(api)
    rt = await location_type(api, c["id"], "ROOT", 10)
    ct = await location_type(api, c["id"], "CHILD", 20)
    other = await location_type(api, c["id"], "OTHER", 30)
    root = await area(api, c["id"], rt["id"], "Root")
    await area(api, c["id"], ct["id"], "Child", root["id"])
    response = await api[0].post(
        ADMIN + "/parent-rules",
        headers=api[2],
        json={"parent_type_id": rt["id"], "child_type_id": other["id"]},
    )
    assert response.status_code == 409
    await request_ok(
        api,
        "POST",
        ADMIN + "/parent-rules",
        {"parent_type_id": rt["id"], "child_type_id": ct["id"]},
        201,
    )


async def test_seed_import_rolls_back_earlier_rows_on_invalid_hierarchy(api):
    from fastapi import HTTPException

    from app.modules.locations.services.common import lock_country, mutation
    from app.seeders.seed_bhutan_locations import upsert_locations

    c, _rt, ct, lt, root, _child, _leaf = await graph(api)
    country_id = uuid.UUID(c["id"])
    records = [
        LocationCreate(
            country_id=country_id,
            location_type_id=ct["id"],
            parent_id=root["id"],
            name="Import valid child",
        ),
        LocationCreate(
            country_id=country_id,
            location_type_id=lt["id"],
            parent_id=root["id"],
            name="Import invalid child",
        ),
    ]
    with pytest.raises(HTTPException):
        async with mutation(api[1]):
            country_row = await lock_country(api[1], country_id)
            await upsert_locations(api[1], country_row, records)
    assert (
        await api[1].scalar(
            select(Location.id).where(Location.name == "Import valid child")
        )
        is None
    )


async def test_import_adopts_uncoded_location_and_preserves_its_dependents(api):
    from app.modules.locations.services.common import lock_country, mutation
    from app.seeders.seed_bhutan_locations import upsert_locations

    c, _rt, ct, _lt, root, child, leaf = await graph(api)
    country_id, child_id = uuid.UUID(c["id"]), uuid.UUID(child["id"])
    child_row = await api[1].get(Location, child_id)
    record = LocationCreate(
        country_id=country_id,
        location_type_id=ct["id"],
        parent_id=root["id"],
        name=child_row.name.upper(),
        code="IMPORT-CHILD",
    )
    async with mutation(api[1]):
        country = await lock_country(api[1], country_id)
        first = await upsert_locations(api[1], country, [record])
    assert first == {"created": 0, "updated": 1, "skipped": 0}
    assert child_row.code == "IMPORT-CHILD"
    assert child_row.name == child["name"]
    assert (await api[1].get(Location, uuid.UUID(leaf["id"]))).parent_id == child_id
    async with mutation(api[1]):
        country = await lock_country(api[1], country_id)
        second = await upsert_locations(api[1], country, [record])
    assert second == {"created": 0, "updated": 0, "skipped": 1}


@pytest.mark.parametrize("conflict_kind", ["moved", "ambiguous"])
async def test_import_rejects_conflicting_identity_without_creating_duplicates(
    api, conflict_kind
):
    from fastapi import HTTPException

    from app.modules.locations.services.common import lock_country, mutation
    from app.seeders.seed_bhutan_locations import upsert_locations

    c, rt, ct, _lt, root, child, _leaf = await graph(api)
    country_id = uuid.UUID(c["id"])
    child_row = await api[1].get(Location, uuid.UUID(child["id"]))
    child_row.code = "IMPORT-CHILD"
    await api[1].commit()
    parent_id = root["id"]
    name = child["name"]
    if conflict_kind == "moved":
        other = await location_service.create(
            api[1],
            LocationCreate(
                country_id=country_id,
                location_type_id=rt["id"],
                name="Alternate import parent",
            ),
        )
        parent_id = other.id
    else:
        other = await location_service.create(
            api[1],
            LocationCreate(
                country_id=country_id,
                location_type_id=ct["id"],
                parent_id=root["id"],
                name="Different import child",
            ),
        )
        name = other.name
    before = await api[1].scalar(
        select(func.count())
        .select_from(Location)
        .where(Location.country_id == country_id)
    )
    with pytest.raises(HTTPException) as error:
        async with mutation(api[1]):
            country = await lock_country(api[1], country_id)
            await upsert_locations(
                api[1],
                country,
                [
                    LocationCreate(
                        country_id=country_id,
                        location_type_id=ct["id"],
                        parent_id=parent_id,
                        name=name,
                        code="IMPORT-CHILD",
                    )
                ],
            )
    assert error.value.status_code == 409
    assert (
        await api[1].scalar(
            select(func.count())
            .select_from(Location)
            .where(Location.country_id == country_id)
        )
        == before
    )


async def test_concurrent_creation_and_deactivation_cannot_leave_active_child():
    from fastapi import HTTPException

    assert TEST_URL
    engine = create_async_engine(TEST_URL)
    country_id = None
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            c = await country_service.create(
                session,
                CountryCreate(iso2="ZV", iso3="ZVV", name="Concurrent validation"),
            )
            country_id = c.id
            rt = await location_type_service.create(
                session,
                LocationTypeCreate(
                    country_id=c.id,
                    code="ROOT",
                    name="Root",
                    category="OTHER",
                    level_order=10,
                ),
            )
            ct = await location_type_service.create(
                session,
                LocationTypeCreate(
                    country_id=c.id,
                    code="CHILD",
                    name="Child",
                    category="OTHER",
                    level_order=20,
                ),
            )
            root = await location_service.create(
                session,
                LocationCreate(country_id=c.id, location_type_id=rt.id, name="Root"),
            )

        async def child_create():
            async with AsyncSession(engine, expire_on_commit=False) as session:
                return await location_service.create(
                    session,
                    LocationCreate(
                        country_id=c.id,
                        location_type_id=ct.id,
                        parent_id=root.id,
                        name="Race child",
                    ),
                )

        async def deactivate():
            async with AsyncSession(engine, expire_on_commit=False) as session:
                return await location_service.set_active(session, root.id, False)

        results = await asyncio.gather(
            child_create(), deactivate(), return_exceptions=True
        )
        assert (
            sum(
                isinstance(result, HTTPException) and result.status_code == 409
                for result in results
            )
            == 1
        )
        async with AsyncSession(engine, expire_on_commit=False) as session:
            parent = await session.get(Location, root.id)
            child = await session.scalar(
                select(Location).where(Location.parent_id == root.id)
            )
            assert child is None or not child.is_active or parent.is_active
    finally:
        if country_id:
            async with AsyncSession(engine) as session:
                await session.execute(
                    delete(Location).where(
                        Location.country_id == country_id,
                        Location.parent_id.is_not(None),
                    )
                )
                await session.execute(
                    delete(Location).where(Location.country_id == country_id)
                )
                await session.execute(
                    delete(LocationType).where(LocationType.country_id == country_id)
                )
                await session.execute(delete(Country).where(Country.id == country_id))
                await session.commit()
        await engine.dispose()


async def test_postman_collection_requests_against_real_api(api):
    await seed_bhutan(api[1])
    collection = json.loads(
        Path("postman/VMIS_Locations.postman_collection.json").read_text(
            encoding="utf-8"
        )
    )
    variables = {item["key"]: item["value"] for item in collection["variable"]}
    variables.update(
        base_url="http://testserver",
        admin_email="location-admin@example.com",
        admin_password="location-test-password-123",
        unprivileged_access_token=api[3]["Authorization"].removeprefix("Bearer "),
    )
    settings = get_settings().model_copy(update={"refresh_cookie_secure": False})
    app.dependency_overrides[get_settings] = lambda: settings

    def interpolate(value):
        return re.sub(r"\{\{([^}]+)\}\}", lambda match: variables[match[1]], value)

    count = 0
    for folder in collection["item"]:
        for item in folder["item"]:
            request = item["request"]
            auth = request.get("auth", collection["auth"])
            headers = {
                header["key"]: interpolate(header["value"])
                for header in request["header"]
            }
            if auth["type"] == "bearer":
                headers["Authorization"] = "Bearer " + interpolate(
                    auth["bearer"][0]["value"]
                )
            url = interpolate(request["url"])
            if "/auth/" in url:
                headers["Origin"] = variables["base_url"]
            body = interpolate(request["body"]["raw"]) if "body" in request else None
            response = await api[0].request(
                request["method"], url, headers=headers, content=body
            )
            script = "\n".join(item["event"][0]["script"]["exec"])
            expected = int(re.search(r"Expected HTTP (\d+)", script)[1])
            assert response.status_code == expected, (
                folder["name"],
                item["name"],
                response.text,
            )
            count += 1
            if expected >= 400:
                continue
            result = response.json()
            assert result["success"] is True and "data" in result
            for name in re.findall(
                r'pm.collectionVariables.set\("([^"]+)", pm.response.json\(\).data.id\)',
                script,
            ):
                variables[name] = result["data"]["id"]
            if item["name"] in {"Admin Login", "Refresh using cookie jar"}:
                variables["access_token"] = result["data"]["access_token"]
            if item["name"] == "List Countries and discover Bhutan":
                variables["bt_country_id"] = next(
                    row["id"] for row in result["data"] if row["iso2"] == "BT"
                )
            if item["name"] == "Root Locations and discover Thimphu":
                assert len(result["data"]) == 20
                variables["bt_root_id"] = next(
                    row["id"] for row in result["data"] if row["name"] == "Thimphu"
                )
    assert count == 51
