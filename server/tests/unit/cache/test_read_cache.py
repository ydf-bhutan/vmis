import asyncio
from unittest.mock import AsyncMock

import pytest
from pydantic import BaseModel
from redis.exceptions import ConnectionError

from app.core import read_cache


class Value(BaseModel):
    name: str


SLOT = read_cache.CacheSlot("test", "browse", ttl=30)
KEY = "vmis:read-cache:{test:test:browse:v1}"


@pytest.mark.asyncio
async def test_outage_and_recovery_never_serve_an_old_revision(monkeypatch):
    redis = AsyncMock()
    version = AsyncMock(return_value="old")
    monkeypatch.setattr(read_cache, "cache_revision", version)
    monkeypatch.setattr(read_cache, "FAILURE_COOLDOWN", 0)
    redis.get.side_effect = [
        ConnectionError("Redis down"),
        b'old\n{"name":"old"}',
        b'old\n{"name":"old"}',
        b'new\n{"name":"new"}',
    ]
    redis.set.return_value = True
    cache = read_cache.ReadCache(redis, "test")
    db = AsyncMock()
    load = AsyncMock(return_value=Value(name="new"))
    assert await cache.read(db, SLOT, Value, load) == Value(name="new")
    version.assert_not_awaited()

    version.return_value = "new"
    assert await cache.read(db, SLOT, Value, load) == Value(name="new")
    assert redis.execute_command.await_args.args[6] == b'new\n{"name":"new"}'
    assert await cache.read(db, SLOT, Value, load) == Value(name="new")
    assert load.await_count == 2


@pytest.mark.asyncio
async def test_corrupt_value_is_rebuilt_and_oversize_payload_is_not_stored(monkeypatch):
    redis = AsyncMock()
    redis.get.return_value = b"current\ninvalid-json"
    redis.set.return_value = True
    monkeypatch.setattr(read_cache, "cache_revision", AsyncMock(return_value="current"))
    cache = read_cache.ReadCache(redis, "test")
    slot = read_cache.CacheSlot("test", "browse", ttl=30, max_bytes=32)
    value = Value(name="long" * 30)
    assert (
        await cache.read(AsyncMock(), slot, Value, AsyncMock(return_value=value))
        == value
    )
    assert redis.execute_command.await_args.args[3:5] == (f"{KEY}:fill", KEY)
    assert redis.execute_command.await_args.args[6] == b""


@pytest.mark.asyncio
async def test_slow_redis_is_bounded_without_swallowing_database_errors(monkeypatch):
    redis = AsyncMock()
    monkeypatch.setattr(read_cache, "COMMAND_TIMEOUT", 0.01)

    async def slow(_key):
        await asyncio.sleep(60)

    redis.get.side_effect = slow
    cache = read_cache.ReadCache(redis, "test")
    load = AsyncMock(side_effect=OSError("database error"))
    with pytest.raises(OSError, match="database error"):
        await asyncio.wait_for(cache.read(AsyncMock(), SLOT, Value, load), timeout=1)
    load.assert_awaited_once()
