"""Catalog API/security contracts against migrated, disposable PostgreSQL."""

import asyncio
import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.modules.audit.models import AuditOutbox
from app.modules.event_types.models import EventType
from app.modules.event_types.schemas.named_catalog import (
    EventTypeCreate,
    OccupationCreate,
    SkillCreate,
)
from app.modules.occupations.models import Occupation
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.skills.models import Skill
from app.seeders.event_skill_permissions import EVENT_SKILL_PERMISSIONS
from app.seeders.occupation_permissions import OCCUPATION_PERMISSIONS
from app.shared import named_catalog_service as service
from tests.support import geography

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
    actor_id = uuid.uuid4()
    evidence = AuditOutbox.payload["actor_user_id"].astext == str(actor_id)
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
            return await service.create(
                db, model, schema(name=name), "Catalog record", actor_id=actor_id
            )

    try:
        results = await asyncio.gather(
            create_one(), create_one(), return_exceptions=True
        )
        assert len([r for r in results if isinstance(r, model)]) == 1
        conflicts = [r for r in results if isinstance(r, HTTPException)]
        assert len(conflicts) == 1 and conflicts[0].status_code == 409
        async with AsyncSession(engine) as db:
            staged = list(await db.scalars(select(AuditOutbox.payload).where(evidence)))
        winner = next(r for r in results if isinstance(r, model))
        assert [event["entity_id"] for event in staged] == [str(winner.id)]
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(delete(model).where(model.name == name))
            await db.execute(delete(AuditOutbox).where(evidence))
            await db.commit()
        await engine.dispose()
