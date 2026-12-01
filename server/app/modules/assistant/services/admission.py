"""Cross-worker stream admission using atomic, time-bounded Redis leases."""

import logging
import uuid
from collections.abc import AsyncIterator, Awaitable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from time import perf_counter
from typing import cast

from anyio import CancelScope
from fastapi import HTTPException
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings

# All keys share a Redis Cluster hash tag. The lease exceeds the 180-second
# stream timeout; it expires after a worker crash without needing renewal.
LEASE_SECONDS = 240
logger = logging.getLogger("uvicorn.error")
_ACQUIRE = """
local now = tonumber(redis.call('TIME')[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now)
if redis.call('EXISTS', KEYS[2]) == 1 then return 1 end
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[2]) then return 2 end
redis.call('SET', KEYS[2], ARGV[1], 'EX', ARGV[3])
redis.call('ZADD', KEYS[1], now + tonumber(ARGV[3]), ARGV[1])
redis.call('EXPIRE', KEYS[1], ARGV[3])
return 0
"""
_RELEASE = """
if redis.call('GET', KEYS[2]) == ARGV[1] then
    redis.call('DEL', KEYS[2])
    redis.call('ZREM', KEYS[1], ARGV[1])
    return 1
end
return 0
"""
_VALID = """
local now = tonumber(redis.call('TIME')[1])
local expiry = redis.call('ZSCORE', KEYS[1], ARGV[1])
if redis.call('GET', KEYS[2]) == ARGV[1] and expiry and tonumber(expiry) > now then
    return 1
end
return 0
"""


class AdmissionUnavailable(Exception):
    pass


@dataclass(frozen=True)
class StreamLease:
    global_key: str
    user_key: str
    token: str


async def acquire(
    redis: Redis, namespace: str, user_id: uuid.UUID, limit: int
) -> tuple[StreamLease | None, str | None]:
    prefix = f"{namespace}:{{vimo-streams}}"
    lease = StreamLease(
        f"{prefix}:active", f"{prefix}:user:{user_id}", uuid.uuid4().hex
    )
    try:
        result = int(
            await cast(
                Awaitable[int],
                redis.eval(
                    _ACQUIRE,
                    2,
                    lease.global_key,
                    lease.user_key,
                    lease.token,
                    str(limit),
                    str(LEASE_SECONDS),
                ),
            )
        )
    except RedisError:
        raise AdmissionUnavailable from None
    if result == 1:
        return None, "A response is already in progress."
    if result == 2:
        return None, "Vimo is busy. Please try again shortly."
    if result != 0:
        raise AdmissionUnavailable
    return lease, None


async def release(redis: Redis, lease: StreamLease) -> None:
    try:
        await cast(
            Awaitable[int],
            redis.eval(_RELEASE, 2, lease.global_key, lease.user_key, lease.token),
        )
    except RedisError:
        # The lease has a bounded expiry even when Redis is unavailable.
        pass


@asynccontextmanager
async def provider_slot(
    redis: Redis, settings: Settings, user_id: uuid.UUID, operation: str
) -> AsyncIterator[None]:
    """Apply the same admission budget to provider calls outside the chat stream."""
    started = perf_counter()
    try:
        lease, rejection = await acquire(
            redis,
            settings.vimo_stream_namespace,
            user_id,
            settings.vimo_max_active_streams,
        )
    except AdmissionUnavailable:
        logger.warning("vimo_provider_admission_unavailable operation=%s", operation)
        raise HTTPException(
            503, "Vimo is temporarily unavailable. Please try again shortly."
        ) from None
    if lease is None:
        logger.info("vimo_provider_admission_rejected operation=%s", operation)
        raise HTTPException(503, rejection or "Vimo is busy. Please try again shortly.")
    outcome = "interrupted"
    try:
        yield
    except TimeoutError:
        outcome = "timeout"
        raise
    except Exception:
        outcome = "failed"
        raise
    else:
        outcome = "complete"
    finally:
        with CancelScope(shield=True):
            await release(redis, lease)
        logger.info(
            "vimo_provider_call_finished operation=%s outcome=%s duration_ms=%d",
            operation,
            outcome,
            round((perf_counter() - started) * 1000),
        )


async def valid(redis: Redis, lease: StreamLease) -> bool:
    try:
        return bool(
            await cast(
                Awaitable[int],
                redis.eval(_VALID, 2, lease.global_key, lease.user_key, lease.token),
            )
        )
    except RedisError:
        raise AdmissionUnavailable from None
