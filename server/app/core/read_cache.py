"""Bounded Redis cache for anonymous projections backed by PostgreSQL revisions."""

import asyncio
import logging
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, Request
from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.read_cache import cache_revision

log = logging.getLogger(__name__)
COMMAND_TIMEOUT = 0.06
WAIT_TIMEOUT = 0.15
LEASE_MS = 5000
FAILURE_COOLDOWN = 2

# Only the lease owner can publish or clear the lease after a slow fill.
_FINISH = """
if redis.call('GET', KEYS[1]) ~= ARGV[1] then return 0 end
if ARGV[2] ~= '' then
    redis.call('SET', KEYS[2], ARGV[2], 'EX', ARGV[3])
end
return redis.call('DEL', KEYS[1])
"""


@dataclass(frozen=True)
class CacheSlot:
    domain: str
    name: str
    ttl: int
    max_bytes: int = 32 * 1024


class ReadCache:
    def __init__(self, redis: Redis, namespace: str) -> None:
        self.redis = redis
        self.namespace = namespace
        self._retry_at = 0.0

    @classmethod
    def from_settings(cls, settings: Settings) -> "ReadCache":
        # An independent, bounded pool on the existing Redis deployment keeps
        # cache traffic from taking connections used for assistant admission.
        redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            decode_responses=False,
            socket_connect_timeout=COMMAND_TIMEOUT,
            socket_timeout=COMMAND_TIMEOUT,
            retry=Retry(NoBackoff(), 0),
            max_connections=8,
        )
        return cls(redis, f"{settings.app_env}:{settings.notification_namespace}")

    async def close(self) -> None:
        await self.redis.aclose()

    async def _command[T](self, command: Callable[[], Awaitable[T]]) -> T:
        try:
            async with asyncio.timeout(COMMAND_TIMEOUT):
                return await command()
        except (RedisError, TimeoutError, OSError):
            current = time.monotonic()
            if current >= self._retry_at:
                log.warning("read_cache_redis_unavailable")
            self._retry_at = current + FAILURE_COOLDOWN
            raise

    def _decode[T: BaseModel](
        self, raw: bytes | None, version: bytes, model: type[T], slot: CacheSlot
    ) -> T | None:
        if (
            not isinstance(raw, bytes)
            or len(raw) > slot.max_bytes
            or not raw.startswith(version)
        ):
            return None
        try:
            return model.model_validate_json(raw[len(version) :])
        except ValidationError:
            log.debug("read_cache_invalid_payload", extra={"domain": slot.domain})
            return None

    async def read[T: BaseModel](
        self,
        db: AsyncSession,
        slot: CacheSlot,
        model: type[T],
        load: Callable[[], Awaitable[T]],
    ) -> T:
        if time.monotonic() < self._retry_at:
            return await load()
        key = f"vmis:read-cache:{{{self.namespace}:{slot.domain}:{slot.name}:v1}}"
        lock = f"{key}:fill"
        token = uuid4().hex
        try:
            raw = await self._command(lambda: self.redis.get(key))
        except (RedisError, TimeoutError, OSError):
            return await load()

        revision = await cache_revision(db, slot.domain)
        if revision is None:
            return await load()
        version = f"{revision}\n".encode()
        if (result := self._decode(raw, version, model, slot)) is not None:
            log.debug("read_cache_hit", extra={"domain": slot.domain})
            return result

        log.debug("read_cache_miss", extra={"domain": slot.domain})
        try:
            claimed = await self._command(
                lambda: self.redis.set(lock, token, nx=True, px=LEASE_MS)
            )
            if not claimed:
                async with asyncio.timeout(WAIT_TIMEOUT):
                    for delay in (0.02, 0.04, 0.06):
                        await asyncio.sleep(delay)
                        raw = await self._command(lambda: self.redis.get(key))
                        if (
                            result := self._decode(raw, version, model, slot)
                        ) is not None:
                            return result
        except (RedisError, TimeoutError, OSError):
            return await load()
        if not claimed:
            return await load()

        payload = b""
        try:
            try:
                raw = await self._command(lambda: self.redis.get(key))
            except (RedisError, TimeoutError, OSError):
                return await load()
            if (result := self._decode(raw, version, model, slot)) is not None:
                return result
            result = await load()
            encoded = version + result.model_dump_json().encode()
            if len(encoded) <= slot.max_bytes:
                payload = encoded
            else:
                log.debug("read_cache_payload_too_large", extra={"domain": slot.domain})
            return result
        finally:
            try:
                ttl = slot.ttl + random.randrange(max(1, slot.ttl // 10))
                await self._command(
                    lambda: self.redis.execute_command(
                        "EVAL", _FINISH, 2, lock, key, token, payload, ttl
                    )
                )
            except (RedisError, TimeoutError, OSError):
                pass


def get_read_cache(request: Request) -> ReadCache | None:
    return getattr(request.app.state, "read_cache", None)


ReadCacheDependency = Annotated[ReadCache | None, Depends(get_read_cache)]


async def cached_read[T: BaseModel](
    cache: ReadCache | None,
    db: AsyncSession,
    slot: CacheSlot | None,
    model: type[T],
    load: Callable[[], Awaitable[T]],
) -> T:
    if cache is None or slot is None:
        return await load()
    return await cache.read(db, slot, model, load)
