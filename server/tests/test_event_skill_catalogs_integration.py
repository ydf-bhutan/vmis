"""Catalog API/security contracts against migrated, disposable PostgreSQL."""

import asyncio
import uuid

import pytest
import pytest_asyncio
import test_locations_integration as geography
from fastapi import HTTPException
from sqlalchemy import delete, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.modules.permissions.models import Permission
from app.modules.event_types.models import EventType
from app.modules.occupations.models import Occupation
from app.modules.skills.models import Skill
from app.modules.event_types.schemas.named_catalog import (
    EventTypeCreate,
    OccupationCreate,
    SkillCreate,
)
from app.shared import named_catalog_service as service
from app.modules.roles.models import Role, RolePermission
from app.seeders.event_skill_permissions import EVENT_SKILL_PERMISSIONS
from app.seeders.occupation_permissions import OCCUPATION_PERMISSIONS

api = geography.api
pytestmark = geography.pytestmark


@pytest_asyncio.fixture
async def catalogs(api):
    role = await api[1].scalar(select(Role).where(Role.code == "TEST_LOCATION_MANAGER"))
    for code in EVENT_SKILL_PERMISSIONS | OCCUPATION_PERMISSIONS:
        permission = await api[1].scalar(
            select(Permission).where(Permission.code == code)
        )
        assert permission is not None, "Migrate the disposable database to head first"
        api[1].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await api[1].commit()
    return api


async def call(ctx, route, method="GET", body=None, expected=200, headers=None):
    response = await ctx[0].request(
        method,
        "/api/v1/" + route,
        json=body,
        headers=ctx[2] if headers is None else headers,
    )
    assert response.status_code == expected, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


@pytest.mark.parametrize("route", ["event-types", "skills", "occupations"])
async def test_catalog_crud_and_duplicates(catalogs, route):
    c = catalogs
    row = (
        await call(
            c,
            route,
            "POST",
            {"name": "  QA First Aid  ", "description": "  Multiline\nplain text.  "},
            201,
        )
    )["data"]
    assert row["name"] == "QA First Aid"
    assert row["description"] == "Multiline\nplain text."
    assert row["is_active"] is True
    assert row["created_at"] and row["updated_at"]
    path = route + "/" + row["id"]
    await call(c, route, "POST", {"name": "qa FIRST aid"}, 409)
    assert (await call(c, path))["data"] == row
    other = (await call(c, route, "POST", {"name": "QA Other"}, 201))["data"]
    await call(c, path, "PUT", {"name": other["name"]}, 409)
    # Collision leaves the original record intact and transaction usable.
    assert (await call(c, path))["data"]["name"] == row["name"]
    saved = (await call(c, path, "PUT", {"name": "QA Renamed"}))["data"]
    assert saved["description"] is None
    assert saved["id"] == row["id"]
    assert saved["is_active"] is True
    assert (await call(c, path + "/status", "PATCH", {"is_active": False}))["data"][
        "is_active"
    ] is False
    assert (await call(c, path + "/status", "PATCH", {"is_active": False}))["data"][
        "is_active"
    ] is False
    await call(c, route, "POST", {"name": "qa renamed"}, 409)
    assert (await call(c, path + "/status", "PATCH", {"is_active": True}))["data"][
        "is_active"
    ] is True
    assert (await call(c, path, "DELETE"))["data"] is None
    await call(c, path, expected=404)
    await call(c, path, "DELETE", expected=404)


@pytest.mark.parametrize("route", ["event-types", "skills", "occupations"])
async def test_catalog_search_pagination_and_status(catalogs, route):
    c = catalogs
    for name, desc in [("QA Alpha", "Needle"), ("QA beta", ""), ("QA Percent%_", None)]:
        await call(c, route, "POST", {"name": name, "description": desc}, 201)
    page = await call(c, route + "?search=QA%20&page_size=2")
    assert page["meta"]["total_items"] == 3
    assert page["meta"]["has_next"] is True
    assert [r["name"] for r in page["data"]] == ["QA Alpha", "QA beta"]
    next_page = await call(c, route + "?search=QA%20&page_size=2&page=2")
    assert next_page["meta"]["has_previous"] is True
    assert [r["name"] for r in next_page["data"]] == ["QA Percent%_"]
    literal = await call(c, route + "?search=%25_")
    assert len(literal["data"]) == 1
    needle = await call(c, route + "?search=needle")
    assert needle["data"][0]["name"] == "QA Alpha"
    row = needle["data"][0]
    await call(c, route + "/" + row["id"] + "/status", "PATCH", {"is_active": False})
    inactive = await call(c, route + "?search=QA%20&is_active=false")
    assert [r["id"] for r in inactive["data"]] == [row["id"]]
    assert (await call(c, route + "?search=QA%20&is_active=true"))["meta"][
        "total_items"
    ] == 2
    assert (await call(c, route + "?search=QA%20&page=99"))["data"] == []
    desc = await call(c, route + "?search=QA%20&sort_by=name&sort_order=desc")
    assert desc["data"][0]["name"] == "QA Percent%_"


@pytest.mark.parametrize(
    "route,limit", [("event-types", 100), ("skills", 150), ("occupations", 150)]
)
async def test_catalog_validation(catalogs, route, limit):
    c = catalogs
    for body in [
        {"name": " "},
        {"name": "x" * (limit + 1)},
        {"name": "QA", "description": "x" * 10001},
        {"name": "QA", "is_active": False},
        {"name": "QA", "code": "UNEXPECTED"},
    ]:
        await call(c, route, "POST", body, 422)
    row = (
        await call(c, route, "POST", {"name": "QA boundaries", "description": " "}, 201)
    )["data"]
    assert row["description"] is None
    path = route + "/" + row["id"]
    await call(c, path, "PUT", {"name": "QA", "is_active": False}, 422)
    await call(c, path + "/status", "PATCH", {"is_active": "false"}, 422)
    await call(c, path + "/status", "PATCH", {"is_active": False, "name": "QA"}, 422)
    for query in [
        "page=0",
        "page_size=101",
        "sort_by=description",
        "sort_order=bad",
        "is_active=bad",
    ]:
        await call(c, route + "?" + query, expected=422)
    await call(c, route + "/bad-uuid", expected=422)
    await call(c, route + "/" + str(uuid.uuid4()), expected=404)


@pytest.mark.parametrize("route", ["event-types", "skills", "occupations"])
async def test_every_catalog_action_enforces_authentication_and_permission(
    catalogs, route
):
    path = route + "/" + str(uuid.uuid4())
    for method, target, body in [
        ("GET", route, None),
        ("POST", route, {"name": "QA"}),
        ("GET", path, None),
        ("PUT", path, {"name": "QA"}),
        ("PATCH", path + "/status", {"is_active": False}),
        ("DELETE", path, None),
    ]:
        await call(catalogs, target, method, body, 401, headers={})
        await call(catalogs, target, method, body, 403, headers=catalogs[3])


@pytest.mark.parametrize(
    "route,module",
    [
        ("event-types", "event_types"),
        ("skills", "skills"),
        ("occupations", "occupations"),
    ],
)
async def test_update_permission_cannot_change_status_or_delete(
    catalogs, route, module
):
    c = catalogs
    row = (await call(c, route, "POST", {"name": "QA separate grants"}, 201))["data"]
    role = await c[1].scalar(select(Role).where(Role.code == "TEST_LOCATION_MANAGER"))
    for action in ("deactivate", "delete"):
        permission = await c[1].scalar(
            select(Permission).where(Permission.code == module + "." + action)
        )
        grant = await c[1].get(RolePermission, (role.id, permission.id))
        await c[1].delete(grant)
    await c[1].commit()
    path = route + "/" + row["id"]
    await call(c, path, "PUT", {"name": "QA editing allowed"})
    await call(c, path, "PUT", {"name": "QA bypass", "is_active": False}, 422)
    await call(c, path + "/status", "PATCH", {"is_active": False}, 403)
    await call(c, path, "DELETE", expected=403)
    assert (await call(c, path))["data"]["is_active"] is True


@pytest.mark.parametrize(
    "model,schema",
    [
        (EventType, EventTypeCreate),
        (Skill, SkillCreate),
        (Occupation, OccupationCreate),
    ],
)
async def test_concurrent_creates_have_one_winner(monkeypatch, model, schema):
    url = make_url(geography.TEST_URL)
    assert url.host in {"localhost", "127.0.0.1"}
    assert "validation" in url.database or "test" in url.database
    engine = create_async_engine(url)
    name = "QA concurrent " + uuid.uuid4().hex
    barrier = asyncio.Event()
    arrived = 0
    original = service.find_name

    async def synchronized_lookup(*args, **kwargs):
        nonlocal arrived
        row = await original(*args, **kwargs)
        arrived += 1
        if arrived == 2:
            barrier.set()
        await asyncio.wait_for(barrier.wait(), 10)
        return row

    monkeypatch.setattr(service, "find_name", synchronized_lookup)

    async def create_one():
        async with AsyncSession(engine, expire_on_commit=False) as db:
            return await service.create(db, model, schema(name=name), "Catalog record")

    try:
        results = await asyncio.gather(
            create_one(), create_one(), return_exceptions=True
        )
        assert len([r for r in results if isinstance(r, model)]) == 1
        conflicts = [r for r in results if isinstance(r, HTTPException)]
        assert len(conflicts) == 1 and conflicts[0].status_code == 409
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(delete(model).where(model.name == name))
            await db.commit()
        await engine.dispose()


@pytest.mark.parametrize(
    "route,table",
    [
        ("event-types", "event_types"),
        ("skills", "skills"),
        ("occupations", "occupations"),
    ],
)
async def test_foreign_key_reference_blocks_delete(catalogs, route, table):
    c = catalogs
    row = (await call(c, route, "POST", {"name": "QA referenced record"}, 201))["data"]
    # This fixture-only relationship is rolled back with the outer transaction.
    await c[1].execute(
        text(
            f"CREATE TABLE qa_catalog_reference (catalog_id uuid REFERENCES {table}(id) ON DELETE RESTRICT)"
        )
    )
    await c[1].execute(
        text("INSERT INTO qa_catalog_reference VALUES (:id)"),
        {"id": uuid.UUID(row["id"])},
    )
    await c[1].commit()
    path = route + "/" + row["id"]
    await call(c, path, "DELETE", expected=409)
    assert (await call(c, path))["data"]["id"] == row["id"]
    await call(c, path + "/status", "PATCH", {"is_active": False})
