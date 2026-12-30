"""Renewable cross-worker notification stream caps."""

import uuid
from dataclasses import dataclass
from time import monotonic

from app.core.rate_limit import (
    LimiterUnavailable,
    RateLimiter,
    Script,
    limited,
    unavailable,
)

LEASE_MS = 45_000
RENEW_SECONDS = 10

ACQUIRE = Script("""
local time = redis.call('TIME')
local now = tonumber(time[1]) * 1000 + math.floor(tonumber(time[2]) / 1000)
local wait = 0
for i, key in ipairs(KEYS) do
    redis.call('ZREMRANGEBYSCORE', key, '-inf', now)
    local limit = tonumber(ARGV[i + 2])
    local count = redis.call('ZCARD', key)
    if count >= limit then
        local first = redis.call('ZRANGE', key, count - limit, count - limit, 'WITHSCORES')
        wait = math.max(wait, tonumber(first[2]) - now)
    end
end
if wait > 0 then
    return math.ceil(wait / 1000)
end
for _, key in ipairs(KEYS) do
    redis.call('ZADD', key, now + tonumber(ARGV[2]), ARGV[1])
    redis.call('PEXPIRE', key, ARGV[2])
end
return 0
""")

RENEW = Script("""
local time = redis.call('TIME')
local now = tonumber(time[1]) * 1000 + math.floor(tonumber(time[2]) / 1000)
for _, key in ipairs(KEYS) do
    local expiry = redis.call('ZSCORE', key, ARGV[1])
    if not expiry or tonumber(expiry) <= now then return 0 end
end
for _, key in ipairs(KEYS) do
    redis.call('ZADD', key, 'XX', now + tonumber(ARGV[2]), ARGV[1])
    redis.call('PEXPIRE', key, ARGV[2])
end
return 1
""")

RELEASE = Script("""
for _, key in ipairs(KEYS) do
    redis.call('ZREM', key, ARGV[1])
end
return 1
""")


@dataclass
class NotificationLease:
    limiter: RateLimiter
    keys: list[str]
    token: str
    # When Redis would drop the lease; a slow reply before then is not a loss.
    expires_at: float = 0

    @classmethod
    async def acquire(
        cls, limiter: RateLimiter, user_id: uuid.UUID
    ) -> "NotificationLease":
        lease = cls(
            limiter,
            [
                limiter.key("notification_stream_global", "deployment"),
                limiter.key("notification_stream_user", str(user_id)),
            ],
            uuid.uuid4().hex,
        )
        started = monotonic()
        try:
            retry = await limiter.execute(
                ACQUIRE,
                lease.keys,
                [
                    lease.token,
                    LEASE_MS,
                    limiter.settings.notification_max_streams,
                    limiter.settings.notification_max_streams_per_user,
                ],
            )
        except LimiterUnavailable:
            limiter.observe("notification_lease", "unavailable_closed", started)
            raise unavailable() from None
        if isinstance(retry, int) and retry > 0:
            limiter.observe("notification_lease", "denied", started)
            raise limited(retry)
        limiter.observe("notification_lease", "within_budget", started)
        lease.expires_at = started + LEASE_MS / 1000
        return lease

    async def renew(self) -> bool:
        started = monotonic()
        try:
            valid = bool(
                await self.limiter.execute(RENEW, self.keys, [self.token, LEASE_MS])
            )
        except LimiterUnavailable:
            self.limiter.observe("notification_lease", "renew_unavailable", started)
            return monotonic() < self.expires_at
        if valid:
            self.expires_at = started + LEASE_MS / 1000
        self.limiter.observe(
            "notification_lease", "renewed" if valid else "lost", started
        )
        return valid

    async def release(self) -> None:
        try:
            await self.limiter.execute(RELEASE, self.keys, [self.token])
        except LimiterUnavailable:
            # Crash, cancellation or Redis loss leaves at most one lease period.
            pass
