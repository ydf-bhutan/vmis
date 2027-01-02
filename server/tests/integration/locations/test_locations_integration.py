from tests.support import geography as fixture_support

pytestmark = fixture_support.pytestmark

import re
import uuid

import pytest
from sqlalchemy import delete, event, func, select
from sqlalchemy.orm import aliased, configure_mappers

from app.core.config import get_settings
from app.main import app
from app.modules.audit.models import AuditOutbox
from app.modules.locations.models import Location, LocationType, LocationTypeParentRule
from app.modules.locations.schemas.location import LocationCreate
from app.modules.locations.services import (
    location_service,
)
from app.modules.permissions.catalog import effective_permissions
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.users.models import User
from app.seeders.seed_bhutan_locations import seed as seed_bhutan
from app.seeders.seed_rbac import seed as seed_rbac
from tests.support.geography import (
    ADMIN,
    LOCATION_PERMISSIONS,
    PUBLIC,
    area,
    clear_locations,
    graph,
    location_type,
    parent_rule,
    request_ok,
)


async def staged(api, entity_id, action):
    """Read events committed for the audit worker."""
    return list(
        await api[1].scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_id"].astext == entity_id,
                AuditOutbox.payload["action"].astext == action,
            )
        )
    )


async def test_delete_unused_records_is_permanent_and_audited(api):
    rt, ct, lt, root, child, leaf = await graph(api)
    for row in (leaf, child, root):
        await request_ok(api, "DELETE", ADMIN + f"/{row['id']}")
        assert (
            await api[0].get(ADMIN + f"/{row['id']}", headers=api[2])
        ).status_code == 404
        [audit] = await staged(api, row["id"], "LOCATION_DELETED")
        assert audit["actor_user_id"] is not None
        assert audit["changes"]["before"]["name"] == row["name"]
        assert audit["changes"]["after"] is None
    for parent, child_type in ((rt, ct), (ct, lt)):
        await request_ok(
            api, "DELETE", ADMIN + f"/parent-rules/{parent['id']}/{child_type['id']}"
        )
    for row in (lt, ct, rt):
        await request_ok(api, "DELETE", ADMIN + f"/types/{row['id']}")
        assert await api[1].get(LocationType, uuid.UUID(row["id"])) is None


async def test_delete_blocks_inactive_children_types_rules_and_historical_assignments(
    api,
):
    from datetime import UTC, datetime

    from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment

    _rt, _ct, lt, root, child, leaf = await graph(api)
    await request_ok(api, "POST", ADMIN + f"/{root['id']}/deactivate?cascade=true")
    for path, dependency in (
        (f"/{child['id']}", "child locations"),
        (f"/types/{lt['id']}", "locations"),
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
        source="ADMIN_MANUAL",
    )
    api[1].add(assignment)
    await api[1].commit()
    response = await api[0].delete(ADMIN + f"/{leaf['id']}", headers=api[2])
    assert response.status_code == 409 and "assignments" in response.json()["detail"]
    assert await staged(api, leaf["id"], "LOCATION_DELETED") == []


async def test_delete_unused_type_still_requires_removing_parent_rules(api):
    await clear_locations(api)
    parent = await location_type(api, "DZONGKHAG")
    child = await location_type(api, "GEWOG")
    await parent_rule(api, parent, child)
    response = await api[0].delete(ADMIN + f"/types/{child['id']}", headers=api[2])
    assert response.status_code == 409 and "parent rules" in response.json()["detail"]


@pytest.mark.parametrize("resource", ["types", "areas"])
async def test_delete_missing_or_disabled_permission(api, resource):
    path = ADMIN + ("" if resource == "areas" else f"/{resource}") + f"/{uuid.uuid4()}"
    response = await api[0].delete(path, headers=api[2])
    assert response.status_code == 404
    permission = api[4][f"locations.{resource}.delete"]
    permission.is_active = False
    await api[1].commit()
    assert (await api[0].delete(path, headers=api[2])).status_code == 403


async def test_bhutan_rejects_extra_types_root_gewogs_and_skipped_levels(api):
    type_ids = dict(
        (await api[1].execute(select(LocationType.code, LocationType.id))).all()
    )
    root_id = await api[1].scalar(
        select(Location.id).where(
            Location.location_type_id == type_ids["DZONGKHAG"],
        )
    )
    # THROMDE is seeded, so a second one is a duplicate; the others are unsupported.
    for code in ("VILLAGE", "THROMDE", "CUSTOM"):
        response = await api[0].post(
            ADMIN + "/types",
            headers=api[2],
            json={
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
            "location_type_id": str(type_ids["GEWOG"]),
            "name": "Invalid root Gewog",
        },
    )
    assert response.status_code == 409
    response = await api[0].post(
        ADMIN,
        headers=api[2],
        json={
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
    # Urban branch: Demkhongs belong only under a Thromde.
    response = await api[0].post(
        ADMIN,
        headers=api[2],
        json={
            "location_type_id": str(type_ids["DEMKHONG"]),
            "parent_id": str(root_id),
            "name": "Skipped Thromde",
        },
    )
    assert response.status_code == 409
    gewog_id = await api[1].scalar(
        select(Location.id).where(Location.location_type_id == type_ids["GEWOG"])
    )
    response = await api[0].post(
        ADMIN,
        headers=api[2],
        json={
            "location_type_id": str(type_ids["DEMKHONG"]),
            "parent_id": str(gewog_id),
            "name": "Demkhong under a Gewog",
        },
    )
    assert response.status_code == 409


async def test_bhutan_seed_includes_thromdes_and_demkhongs(api):
    thromde = aliased(Location)
    thromde_type, demkhong_type = aliased(LocationType), aliased(LocationType)
    rows = (
        await api[1].execute(
            select(thromde.name, Location.name)
            .join(thromde_type, thromde.location_type_id == thromde_type.id)
            .join(Location, Location.parent_id == thromde.id)
            .join(demkhong_type, Location.location_type_id == demkhong_type.id)
            .where(
                thromde_type.code == "THROMDE",
                demkhong_type.code == "DEMKHONG",
            )
        )
    ).all()
    assert len(rows) == 25
    assert ("Thimphu Thromde", "Motithang") in rows
    assert {name for name, _ in rows} == {
        "Thimphu Thromde",
        "Phuentsholing Thromde",
        "Gelephu Thromde",
        "Samdrup Jongkhar Thromde",
    }


async def test_address_choices_are_in_alphabetical_order(api):
    roots = await request_ok(api, "GET", PUBLIC + "/roots", auth=False)
    names = [row["name"] for row in roots]
    assert len(names) == 20 and names == sorted(names)
    thimphu = next(row for row in roots if row["name"] == "Thimphu")
    path = PUBLIC + f"/{thimphu['id']}/children"
    names = [row["name"] for row in await request_ok(api, "GET", path, auth=False)]
    assert len(names) > 1 and names == sorted(names)


async def test_normalization_refuses_to_drop_referenced_village_and_rolls_back(api):
    from fastapi import HTTPException

    from app.modules.users.models import UserProfile

    gewog_type = await api[1].scalar(
        select(LocationType).where(LocationType.code == "GEWOG")
    )
    gewog = await api[1].scalar(
        select(Location).where(Location.location_type_id == gewog_type.id)
    )
    village_type = LocationType(
        code="VILLAGE",
        name="Legacy Village",
        category="LOCALITY",
        level_order=40,
    )
    api[1].add(village_type)
    await api[1].flush()
    village = Location(
        location_type_id=village_type.id,
        parent_id=gewog.id,
        name="Referenced legacy village",
    )
    api[1].add(village)
    await api[1].flush()
    user = await api[1].scalar(
        select(User).where(User.email == "location-user@example.com")
    )
    api[1].add(UserProfile(user_id=user.id, location_id=village.id))
    await api[1].commit()
    village_id, type_id = village.id, village_type.id
    with pytest.raises(HTTPException) as error:
        await seed_bhutan(api[1])
    assert error.value.status_code == 409 and "user profiles" in error.value.detail
    assert await api[1].get(Location, village_id) is not None
    assert await api[1].get(LocationType, type_id) is not None


async def test_type_crud_duplicate_and_same_level_allowed(api):
    await clear_locations(api)
    t = await location_type(api, "GEWOG")
    await location_type(api, "THROMDE")  # Shares the Gewog level.
    r = await api[0].post(
        ADMIN + "/types",
        headers=api[2],
        json={"code": "gewog", "name": "Gewog", "category": "OTHER", "level_order": 20},
    )
    assert r.status_code == 409 and "already exists" in r.json()["detail"]
    r = await api[0].patch(
        ADMIN + "/types/" + t["id"], headers=api[2], json={"code": "THROMDE"}
    )
    assert r.status_code == 409 and "already exists" in r.json()["detail"]
    t = await request_ok(api, "PATCH", ADMIN + "/types/" + t["id"], {"name": "Updated"})
    assert t["name"] == "Updated"
    await request_ok(api, "POST", ADMIN + "/types/" + t["id"] + "/deactivate")
    await request_ok(api, "POST", ADMIN + "/types/" + t["id"] + "/activate")


@pytest.mark.parametrize(
    "case", ["unsupported", "same_type", "reversed", "duplicate", "inactive"]
)
async def test_invalid_parent_rules(api, case):
    rt, ct, lt, _root, _child, _leaf = await graph(api)
    if case == "unsupported":
        ct = lt
    if case == "same_type":
        ct = rt
    if case == "reversed":
        rt, ct = ct, rt
    if case == "inactive":
        ct = await location_type(api, "THROMDE", is_active=False)
    r = await api[0].post(
        ADMIN + "/parent-rules",
        headers=api[2],
        json={"parent_type_id": rt["id"], "child_type_id": ct["id"]},
    )
    assert r.status_code == 409
    if case == "inactive":
        assert "active location types" in r.json()["detail"]


async def test_rules_cannot_invalidate_existing_data(api):
    rt, ct, _lt, _root, _child, _leaf = await graph(api)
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
    unused = await location_type(api, "THROMDE")
    await parent_rule(api, rt, unused)
    await request_ok(api, "DELETE", ADMIN + f"/parent-rules/{rt['id']}/{unused['id']}")


@pytest.mark.parametrize(
    "case,detail",
    [
        ("unsupported", "Bhutan hierarchy"),
        ("no_rule", "not permitted by the parent rules"),
        ("inactive_parent", "active parent"),
        ("inactive_type", "active type"),
        ("duplicate", "already exists"),
        ("invalid_root", "Only Dzongkhags"),
    ],
)
async def test_invalid_area_creation(api, case, detail):
    _rt, ct, lt, root, _child, _leaf = await graph(api)
    body = {
        "location_type_id": ct["id"],
        "parent_id": root["id"],
        "name": "Another child",
    }
    if case == "unsupported":
        body["location_type_id"] = lt["id"]
    if case == "no_rule":
        body["location_type_id"] = (await location_type(api, "THROMDE"))["id"]
    if case == "inactive_parent":
        await request_ok(
            api, "POST", ADMIN + "/" + root["id"] + "/deactivate?cascade=true"
        )
    if case == "inactive_type":
        inactive = await location_type(api, "THROMDE", is_active=False)
        body["location_type_id"] = inactive["id"]
    if case == "duplicate":
        body["name"] = "  TEST CHILD  "
    if case == "invalid_root":
        body["parent_id"] = None
    response = await api[0].post(ADMIN, headers=api[2], json=body)
    assert response.status_code == 409 and detail in response.json()["detail"]


async def test_duplicate_roots_and_same_name_under_different_parent(api):
    rt, ct, lt, _root, _child, _leaf = await graph(api)
    assert (
        await api[0].post(
            ADMIN,
            headers=api[2],
            json={"location_type_id": rt["id"], "name": "test root"},
        )
    ).status_code == 409
    second = await area(api, rt["id"], "Second root")
    second_child = await area(api, ct["id"], "Test Child", second["id"])
    await area(api, lt["id"], "Test Village", second_child["id"])


async def test_move_update_path_and_cycle(api):
    rt, _ct, _lt, root, child, leaf = await graph(api)
    for target, parent in [(root, leaf), (child, leaf), (root, root)]:
        r = await api[0].post(
            ADMIN + "/" + target["id"] + "/move",
            headers=api[2],
            json={"parent_id": parent["id"]},
        )
        assert r.status_code == 409
    second = await area(api, rt["id"], "Second root")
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
    _rt, ct, _lt, root, child, leaf = await graph(api)
    for url in [
        ADMIN + "/" + root["id"] + "/deactivate",
        ADMIN + "/types/" + ct["id"] + "/deactivate",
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
    _rt, _ct, _lt, root, child, leaf = await graph(api)
    hierarchy = await request_ok(api, "GET", PUBLIC + "/hierarchy", auth=False)
    assert len(hierarchy["types"]) == 3 and len(hierarchy["parent_rules"]) == 2
    roots = await request_ok(api, "GET", PUBLIC + "/roots", auth=False)
    assert [r["id"] for r in roots] == [root["id"]]
    children = await request_ok(
        api,
        "GET",
        PUBLIC + f"/{root['id']}/children?location_type_code=gewog",
        auth=False,
    )
    assert children[0]["id"] == child["id"]
    results = await request_ok(
        api,
        "GET",
        PUBLIC + "/search?q=VILLAGE&limit=1",
        auth=False,
    )
    assert results[0]["id"] == leaf["id"]
    assert await request_ok(api, "GET", PUBLIC + "/search?q=%25", auth=False) == []
    r = await api[0].get(ADMIN + "?page_size=1&page=2&sort=-name", headers=api[2])
    assert r.json()["meta"]["total_items"] == 3 and len(r.json()["data"]) == 1
    for url in [
        PUBLIC + "/areas?page_size=101",
        PUBLIC + "/search?q=x&limit=101",
        ADMIN + "/tree?max_depth=11",
    ]:
        assert (await api[0].get(url, headers=api[2])).status_code == 422


async def test_bounded_tree_and_no_per_node_queries(api):
    _rt, _ct, _lt, root, child, leaf = await graph(api)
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
        result = await request_ok(api, "GET", ADMIN + "/tree?max_depth=2")
    finally:
        event.remove(bind.engine.sync_engine, "before_cursor_execute", observe)
    assert result[0]["children"][0]["children"][0]["id"] == leaf["id"]
    assert len(counts) <= 7


async def test_tree_node_limit(api):
    await clear_locations(api)
    rt = await location_type(api, "DZONGKHAG")
    api[1].add_all(
        [
            Location(
                location_type_id=uuid.UUID(rt["id"]),
                name=f"Test node {i}",
            )
            for i in range(1001)
        ]
    )
    await api[1].commit()
    assert (await api[0].get(ADMIN + "/tree", headers=api[2])).status_code == 409


@pytest.mark.parametrize(
    "method,path,body",
    [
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
    _rt, ct, _lt, root, _child, _leaf = await graph(api)
    await request_ok(api, "POST", ADMIN + f"/{root['id']}/deactivate?cascade=true")
    api[4]["locations.read_inactive"].is_active = False
    await api[1].commit()
    for url in (ADMIN + "?include_inactive=true", ADMIN + "/" + root["id"]):
        assert (await api[0].get(url, headers=api[2])).status_code == 403
    api[4]["locations.areas.create"].is_active = False
    await api[1].commit()
    response = await api[0].post(
        ADMIN,
        headers=api[2],
        json={"location_type_id": ct["id"], "name": "Forbidden"},
    )
    assert response.status_code == 403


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
    await seed_bhutan(api[1])
    first_rows = list((await api[1].scalars(select(Location))).all())
    ids = {r.id for r in first_rows}
    leaf = next(r for r in first_rows if r.name == "Dhur Lusibee")
    response = await api[0].get(f"{PUBLIC}/{leaf.id}/path")
    assert response.status_code == 200
    assert [r["name"] for r in response.json()["data"]["locations"]] == [
        "Bumthang",
        "Chhoekhor",
        "Dhur Lusibee",
    ]
    edited = next(r for r in first_rows if r.name == "Nangisphel Zangling Zhabjethang")
    edited.is_active = False
    await api[1].commit()
    second = await seed_bhutan(api[1])
    assert (
        second["dzongkhags"]["created"]
        == second["types"]["created"]
        == second["rules"]["created"]
        == 0
    )
    assert second["gewogs"]["created"] == second["chiwogs"]["created"] == 0
    assert second["thromdes"]["created"] == second["demkhongs"]["created"] == 0
    assert edited.name == "Nangisphel Zangling Zhabjethang"
    assert edited.is_active is False
    assert set((await api[1].scalars(select(Location.id))).all()) == ids
    for code, expected in (
        ("GEWOG", 205),
        ("CHIWOG", 1044),
        ("THROMDE", 4),
        ("DEMKHONG", 25),
    ):
        assert (
            await api[1].scalar(
                select(func.count())
                .select_from(Location)
                .join(LocationType, LocationType.id == Location.location_type_id)
                .where(LocationType.code == code)
            )
            == expected
        )
    dt = await api[1].scalar(
        select(LocationType).where(LocationType.code == "DZONGKHAG")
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
                    .where(Role.code == "ADMIN", Permission.is_active.is_(True))
                )
            ).all()
        )
        assert set(LOCATION_PERMISSIONS) <= effective_permissions(codes)
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    "case,constraint",
    [
        ("type", "fk_locations_type"),
        ("parent", "fk_locations_parent"),
        ("latitude", "ck_locations_latitude"),
        ("duplicate", "uq_locations_sibling_name"),
        ("duplicate_root", "uq_locations_root_name"),
        ("duplicate_type", "uq_location_types_code"),
        ("delete_type", "fk_locations_type"),
        ("delete_parent", "fk_locations_parent"),
    ],
)
async def test_database_constraints_without_service(api, case, constraint):
    rt, ct, _lt, root, _child, _leaf = await graph(api)
    from sqlalchemy.exc import IntegrityError

    data = {
        "location_type_id": uuid.UUID(ct["id"]),
        "parent_id": uuid.UUID(root["id"]),
        "name": "Unique direct row",
    } | {
        "type": {"location_type_id": uuid.uuid4()},
        "parent": {"parent_id": uuid.uuid4()},
        "latitude": {"latitude": 91},
        "duplicate": {"name": " TEST CHILD "},
        "duplicate_root": {
            "location_type_id": uuid.UUID(rt["id"]),
            "parent_id": None,
            "name": "test root",
        },
    }.get(case, {})
    with pytest.raises(IntegrityError, match=constraint):
        async with api[1].begin_nested():
            if case == "duplicate_type":
                api[1].add(
                    LocationType(
                        code="GEWOG", name="Again", category="OTHER", level_order=20
                    )
                )
            elif case.startswith("delete"):
                # A parent rule would protect the type first.
                await api[1].execute(delete(LocationTypeParentRule))
                model, row = (
                    (LocationType, rt) if case == "delete_type" else (Location, root)
                )
                await api[1].execute(
                    delete(model).where(model.id == uuid.UUID(row["id"]))
                )
            else:
                api[1].add(Location(**data))
            await api[1].flush()


async def test_openapi_and_registered_models(api):
    configure_mappers()
    spec = app.openapi()
    assert ADMIN + "/tree" in spec["paths"]
    assert "delete" in spec["paths"][ADMIN + "/{location_id}"]
    assert "delete" in spec["paths"][ADMIN + "/types/{type_id}"]
    assert not [path for path in spec["paths"] if "countr" in path]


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
                )
                assert response.status_code == expected, (method, path, response.text)


async def test_first_rule_cannot_invalidate_unconfigured_edges(api):
    await clear_locations(api)
    rt = await location_type(api, "DZONGKHAG")
    ct = await location_type(api, "GEWOG")
    other = await location_type(api, "THROMDE")
    root = await area(api, rt["id"], "Root")
    await area(api, ct["id"], "Child", root["id"])
    response = await api[0].post(
        ADMIN + "/parent-rules",
        headers=api[2],
        json={"parent_type_id": rt["id"], "child_type_id": other["id"]},
    )
    assert response.status_code == 409
    await parent_rule(api, rt, ct)


async def test_seed_import_rolls_back_earlier_rows_on_invalid_hierarchy(api):
    from fastapi import HTTPException

    from app.modules.locations.services.common import lock_locations, mutation
    from app.seeders.seed_bhutan_locations import upsert_locations

    _rt, ct, lt, root, _child, _leaf = await graph(api)
    records = [
        LocationCreate(
            location_type_id=ct["id"],
            parent_id=root["id"],
            name="Import valid child",
        ),
        LocationCreate(
            location_type_id=lt["id"],
            parent_id=root["id"],
            name="Import invalid child",
        ),
    ]
    with pytest.raises(HTTPException):
        async with mutation(api[1]):
            await lock_locations(api[1])
            await upsert_locations(api[1], records)
    assert (
        await api[1].scalar(
            select(Location.id).where(Location.name == "Import valid child")
        )
        is None
    )


async def test_import_matches_existing_sibling_name_and_preserves_dependents(api):
    from app.modules.locations.services.common import lock_locations, mutation
    from app.seeders.seed_bhutan_locations import upsert_locations

    _rt, ct, _lt, root, child, leaf = await graph(api)
    child_id = uuid.UUID(child["id"])
    child_row = await api[1].get(Location, child_id)
    record = LocationCreate(
        location_type_id=ct["id"],
        parent_id=root["id"],
        name=child_row.name.upper(),
    )
    async with mutation(api[1]):
        await lock_locations(api[1])
        first = await upsert_locations(api[1], [record])
    assert first == {"created": 0, "updated": 0, "skipped": 1}
    assert child_row.name == child["name"]
    assert (await api[1].get(Location, uuid.UUID(leaf["id"]))).parent_id == child_id
    async with mutation(api[1]):
        await lock_locations(api[1])
        second = await upsert_locations(api[1], [record])
    assert second == {"created": 0, "updated": 0, "skipped": 1}


async def test_import_rejects_ambiguous_alias_without_creating_duplicates(api):
    from fastapi import HTTPException

    from app.modules.locations.services.common import lock_locations, mutation
    from app.seeders.seed_bhutan_locations import upsert_locations

    _rt, ct, _lt, root, child, _leaf = await graph(api)
    other = await location_service.create(
        api[1],
        LocationCreate(
            location_type_id=ct["id"],
            parent_id=root["id"],
            name="Different import child",
        ),
        actor_id=uuid.uuid4(),
    )
    before = await api[1].scalar(select(func.count()).select_from(Location))
    with pytest.raises(HTTPException) as error:
        async with mutation(api[1]):
            await lock_locations(api[1])
            await upsert_locations(
                api[1],
                [
                    LocationCreate(
                        location_type_id=ct["id"],
                        parent_id=root["id"],
                        name=child["name"],
                    )
                ],
                seed_codes=["IMPORT-CHILD"],
                aliases={"IMPORT-CHILD": [other.name]},
            )
    assert error.value.status_code == 409
    assert await api[1].scalar(select(func.count()).select_from(Location)) == before
