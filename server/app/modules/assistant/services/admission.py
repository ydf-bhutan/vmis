"""Cross-worker stream admission using atomic, time-bounded Redis leases."""

import uuid
from collections.abc import Awaitable
from dataclasses import dataclass
from typing import cast

from redis.asyncio import Redis
from redis.exceptions import RedisError

# All keys share a Redis Cluster hash tag. The lease exceeds the 180-second
# stream timeout; it expires after a worker crash without needing renewal.
LEASE_SECONDS = 240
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
