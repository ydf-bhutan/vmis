"""Exercise the mounted API with isolated PostgreSQL and Redis."""

import asyncio
import os
from datetime import date
from unittest.mock import AsyncMock
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
import pytest
from pydantic import BaseModel, SecretStr
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.core.read_cache import CacheSlot, ReadCache, get_read_cache
from app.db.session import get_db
from app.main import app
from app.modules.catalogs.routers import public as public_catalogs
from app.modules.locations.services import network_service
from app.modules.qualifications.models.qualification import Qualification
from app.modules.resource_categories.models import ResourceCategory
from app.modules.resources.models import Resource
from app.modules.resources.routers import public

pytestmark = [pytest.mark.database, pytest.mark.asyncio]


@pytest.fixture
def cache_settings():
    url = os.environ.get("TEST_READ_CACHE_REDIS_URL")
    if not url:
        pytest.skip(
            "Set TEST_READ_CACHE_REDIS_URL and TEST_DATABASE_URL for real cache tests"
        )
    parsed = urlsplit(url)
    if (
        parsed.scheme != "redis"
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.port != 56379
        or parsed.query
    ):
        pytest.fail("TEST_READ_CACHE_REDIS_URL must use the isolated local port 56379")
    return get_settings().model_copy(
        update={
            "redis_url": SecretStr(url),
            "notification_namespace": f"test-{uuid4().hex}",
        }
    )


async def test_public_resource_cache_respects_commits_rollback_and_visibility(
    cache_settings, integration_engine, monkeypatch
):
    sessions = async_sessionmaker(integration_engine, expire_on_commit=False)
    category = ResourceCategory(name=f"Cache integration {uuid4().hex}")
    qualification = Qualification(name=f"Cache qualification {uuid4().hex}")
    async with sessions.begin() as db:
        db.add_all([category, qualification])
        await db.flush()
        resource = Resource(
            name="Public learning guide",
            resource_category_id=category.id,
            resource_date=date(2026, 1, 1),
            status="ACTIVE",
            is_public=True,
        )
        db.add(resource)

    cache = ReadCache.from_settings(cache_settings)
    previous = app.dependency_overrides.copy()

    async def override_db():
        async with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_read_cache] = lambda: cache
    listing = AsyncMock(wraps=public.repo.list_rows)
    overview = AsyncMock(wraps=network_service.repo.overview)
    qualifications = AsyncMock(wraps=public_catalogs.list_qualifications)
    monkeypatch.setattr(public.repo, "list_rows", listing)
    monkeypatch.setattr(network_service.repo, "overview", overview)
    monkeypatch.setattr(public_catalogs, "list_qualifications", qualifications)
    key = f"vmis:read-cache:{{{cache.namespace}:resources:browse-12-all:v1}}"
    network_key = f"vmis:read-cache:{{{cache.namespace}:network:map:v1}}"
    qualification_key = (
        f"vmis:read-cache:{{{cache.namespace}:qualifications:browse:v1}}"
    )
    url = "/api/v1/public/resources?page_size=12"
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            map_url = "/api/v1/locations/network"
            map_response = await client.get(map_url)
            assert map_response.status_code == 200
            assert (await client.get(map_url)).json() == map_response.json()
            assert (await client.get(f"{map_url}/{uuid4()}")).status_code == 404
            assert overview.await_count == 1

            quals_url = "/api/v1/public/qualifications"
            quals_response = await client.get(quals_url)
            assert quals_response.status_code == 200
            assert (await client.get(quals_url)).json() == quals_response.json()
            assert qualifications.await_count == 1

            first = await client.get(url)
            assert first.status_code == 200
            assert any(row["id"] == str(resource.id) for row in first.json()["data"])
            assert (await client.get(url)).json() == first.json()
            assert listing.await_count == 1
            assert await cache.redis.ttl(key) > 0

            async with sessions() as writer:
                changed = await writer.get(Resource, resource.id)
                changed.is_public = False
                changed.access_all = False
                await writer.flush()
                assert (await client.get(url)).json() == first.json()
                await writer.rollback()
            assert (await client.get(url)).json() == first.json()
            assert listing.await_count == 1

            async with sessions.begin() as writer:
                changed = await writer.get(Resource, resource.id)
                changed.is_public = False
                changed.access_all = False
                renamed = await writer.get(Qualification, qualification.id)
                renamed.name = "Cache integration updated qualification"
            assert (await client.get(quals_url)).status_code == 200
            assert qualifications.await_count == 2
            assert b"Public learning guide" in await cache.redis.get(key)
            revised = await client.get(url)
            assert revised.status_code == 200
            assert all(row["id"] != str(resource.id) for row in revised.json()["data"])
            assert (await client.get(url)).json() == revised.json()
            assert listing.await_count == 2
            assert (
                await client.get(f"/api/v1/public/resources/{resource.id}")
            ).status_code == 404

            assert (await client.get(url + "&search=Public")).status_code == 200
            assert (await client.get(url + "&search=Public")).status_code == 200
            assert listing.await_count == 4
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        await cache.redis.delete(key, network_key, qualification_key)
        await cache.close()
        async with sessions.begin() as db:
            await db.delete(await db.get(Resource, resource.id))
            await db.delete(await db.get(ResourceCategory, category.id))
            await db.delete(await db.get(Qualification, qualification.id))


class Value(BaseModel):
    revision: str


async def test_two_workers_coalesce_a_miss(cache_settings, integration_engine):
    sessions = async_sessionmaker(integration_engine)
    first, second = (
        ReadCache.from_settings(cache_settings),
        ReadCache.from_settings(cache_settings),
    )
    slot = CacheSlot("qualifications", "test", ttl=30)
    key = f"vmis:read-cache:{{{first.namespace}:qualifications:test:v1}}"
    started = asyncio.Event()

    async def slow_load():
        started.set()
        await asyncio.sleep(0.04)
        return Value(revision="current")

    load = AsyncMock(side_effect=slow_load)
    try:
        async with sessions() as left, sessions() as right:
            async with asyncio.TaskGroup() as tasks:
                a = tasks.create_task(first.read(left, slot, Value, load))
                await asyncio.wait_for(started.wait(), timeout=2)
                b = tasks.create_task(second.read(right, slot, Value, load))
            assert a.result() == b.result() == Value(revision="current")
        load.assert_awaited_once()
    finally:
        await first.redis.delete(key, f"{key}:fill")
        await first.close()
        await second.close()


async def test_worker_that_loses_lease_cannot_overwrite_new_fill(
    cache_settings, integration_engine
):
    sessions = async_sessionmaker(integration_engine)
    first, second = (
        ReadCache.from_settings(cache_settings),
        ReadCache.from_settings(cache_settings),
    )
    slot = CacheSlot("qualifications", "test", ttl=30)
    key = f"vmis:read-cache:{{{first.namespace}:qualifications:test:v1}}"
    started, finish = asyncio.Event(), asyncio.Event()

    async def slow_load():
        started.set()
        await finish.wait()
        return Value(revision="old fill")

    load_new = AsyncMock(return_value=Value(revision="new fill"))
    try:
        async with sessions() as left, sessions() as right:
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(first.read(left, slot, Value, slow_load))
                await asyncio.wait_for(started.wait(), timeout=2)
                # Simulate lease expiry without waiting for the full lease.
                await second.redis.delete(f"{key}:fill")
                try:
                    assert await second.read(right, slot, Value, load_new) == Value(
                        revision="new fill"
                    )
                finally:
                    finish.set()
            assert await second.read(right, slot, Value, load_new) == Value(
                revision="new fill"
            )
        load_new.assert_awaited_once()
    finally:
        await first.redis.delete(key, f"{key}:fill")
        await first.close()
        await second.close()
