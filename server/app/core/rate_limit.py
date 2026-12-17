"""Distributed request admission backed by the private Redis instance."""

import asyncio
import hashlib
import hmac
import ipaddress
import logging
from collections.abc import Awaitable
from dataclasses import dataclass
from time import monotonic
from typing import cast

from fastapi import HTTPException, Request
from redis.asyncio import BlockingConnectionPool, Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import NoScriptError, RedisError
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings
from app.core.rate_limit_policies import (
    CERTIFICATE_VERIFY_PREFIX,
    EXEMPT,
    PASSWORD_WORK,
    POLICIES,
    PUBLIC_SEARCH_PATHS,
    RECOVERY_PATH,
    SOURCE_ROUTES,
    PolicyID,
    actor_cost,
)
from app.shared.responses import ApiResponse

logger = logging.getLogger("uvicorn.error")
UNAVAILABLE = "This service is temporarily unavailable. Try again shortly."
RECOVERY_RESPONSE_FLOOR = 0.35
_RECOVERY_STARTED = "recovery_started"
_SECOND_US = 1_000_000
_CIRCUIT_SECONDS = 2
_CIRCUIT_FAILURES = 3
_REPORT_SECONDS = 30

# GCRA: store the next theoretical arrival time in microseconds. A rejected
# enforced bucket prevents all charges in this stage. A shadow rejection leaves
# that bucket unchanged. MSET performs all allocating writes before expiry.
_BUCKETS = """
local time = redis.call('TIME')
local now = tonumber(time[1]) * 1000000 + tonumber(time[2])
local retries, writes, ttls = {}, {}, {}
local blocked = false
for i, key in ipairs(KEYS) do
    local offset = (i - 1) * 3
    local interval = tonumber(ARGV[offset + 1])
    local burst = tonumber(ARGV[offset + 2])
    local tat = math.max(now, tonumber(redis.call('GET', key)) or 0)
    local wait = math.max(0, tat - now - interval * (burst - 1))
    retries[i] = math.ceil(wait / 1000000)
    if wait == 0 then
        writes[#writes + 1] = key
        writes[#writes + 1] = string.format('%.0f', tat + interval)
        ttls[#ttls + 1] = math.ceil((tat + interval - now) / 1000) + 1
    elseif ARGV[offset + 3] == '1' then
        blocked = true
    end
end
if not blocked and #writes > 0 then
    redis.call('MSET', unpack(writes))
    for i, ttl in ipairs(ttls) do
        redis.call('PEXPIRE', writes[2 * i - 1], ttl)
    end
end
return retries
"""


class LimiterUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Script:
    source: str

    @property
    def sha(self) -> str:
        return hashlib.sha1(self.source.encode(), usedforsecurity=False).hexdigest()


BUCKETS = Script(_BUCKETS)


@dataclass
class DecisionStats:
    count: int = 0
    total_ms: float = 0
    max_ms: float = 0


def limited(retry_after: int) -> HTTPException:
    return HTTPException(
        429,
        "Too many requests. Try again shortly.",
        headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"},
    )


def unavailable() -> HTTPException:
    return HTTPException(503, UNAVAILABLE, headers={"Cache-Control": "no-store"})


def accepted_recovery() -> ApiResponse[None]:
    return ApiResponse[None](
        message="If this email is eligible, we’ll send a password reset link.",
        data=None,
    )


def canonical_client_ip(request: Request, *, group_ipv6: bool = False) -> str | None:
    if request.client is None:
        return None
    host = request.client.host
    if len(host) > 45 or "%" in host:
        return None
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        if group_ipv6:
            return str(ipaddress.IPv6Network((address, 64), strict=False))
    return str(address)


class RateLimiter:
    def __init__(self, redis: Redis, settings: Settings, secret: str) -> None:
        self.redis = redis
        self.settings = settings
        self.prefix = f"{settings.notification_namespace}:rate-limit:v1:"
        self.secret = secret.encode()
        self.retry_at = 0.0
        self.failures = 0
        self.probing = False
        self.report_at = monotonic() + _REPORT_SECONDS
        self.stats: dict[tuple[str, str], DecisionStats] = {}

    @classmethod
    def from_settings(cls, settings: Settings) -> "RateLimiter | None":
        secret = settings.rate_limit_hmac_key
        if secret is None:
            if settings.app_env == "production":
                raise RuntimeError("Production requires RATE_LIMIT_HMAC_KEY")
            return None
        timeout = settings.rate_limit_timeout_ms / 1000
        pool = BlockingConnectionPool.from_url(
            (settings.rate_limit_redis_url or settings.redis_url).get_secret_value(),
            max_connections=settings.rate_limit_max_connections,
            timeout=timeout,
            socket_connect_timeout=timeout,
            socket_timeout=timeout,
            retry=Retry(NoBackoff(), 0),
            lib_name=None,
            lib_version=None,
        )
        return cls(Redis.from_pool(pool), settings, secret.get_secret_value())

    async def close(self) -> None:
        self.flush_stats()
        await self.redis.aclose()

    def key(self, policy_id: str, identity: str) -> str:
        if len(identity) > 512:
            raise ValueError("Limiter identity is too long")
        message = f"{self.prefix}{policy_id}:{identity}".encode()
        digest = hmac.digest(self.secret, message, "sha256").hex()
        return f"{self.prefix}{policy_id}:{digest}"

    def flush_stats(self) -> None:
        for (policy_id, outcome), stats in self.stats.items():
            logger.info(
                "rate_limit_decisions policy=%s outcome=%s count=%d total_ms=%.2f max_ms=%.2f",
                policy_id,
                outcome,
                stats.count,
                stats.total_ms,
                stats.max_ms,
            )
        self.stats.clear()
        self.report_at = monotonic() + _REPORT_SECONDS

    def observe(self, policy_id: str, outcome: str, started: float) -> None:
        stats = self.stats.setdefault((policy_id, outcome), DecisionStats())
        duration = (monotonic() - started) * 1000
        stats.count += 1
        stats.total_ms += duration
        stats.max_ms = max(duration, stats.max_ms)
        if monotonic() >= self.report_at:
            self.flush_stats()

    async def execute(
        self, script: Script, keys: list[str], args: list[int | str]
    ) -> object:
        # Only one probe per worker after degradation. No ambiguous write is
        # replayed, including a timeout during the script-cache fallback.
        probe = self.retry_at != 0
        if monotonic() < self.retry_at or (probe and self.probing):
            raise LimiterUnavailable
        if probe:
            self.probing = True
        values = [*keys, *(str(arg) for arg in args)]
        try:
            async with asyncio.timeout(self.settings.rate_limit_timeout_ms / 1000):
                try:
                    result = await cast(
                        Awaitable[object],
                        self.redis.evalsha(script.sha, len(keys), *values),
                    )
                except NoScriptError:
                    result = await cast(
                        Awaitable[object],
                        self.redis.eval(script.source, len(keys), *values),
                    )
            self.failures = 0
            if probe:
                self.retry_at = 0
            return result
        except (RedisError, TimeoutError) as error:
            if self.retry_at == 0 or probe:
                logger.warning(
                    "rate_limit_redis_unavailable error=%s", type(error).__name__
                )
            # This request still follows its outage policy. One slow command must
            # not also reject the next two seconds of unrelated logins.
            self.failures += 1
            if probe or self.failures >= _CIRCUIT_FAILURES:
                self.retry_at = monotonic() + _CIRCUIT_SECONDS
            raise LimiterUnavailable from None
        finally:
            if probe:
                self.probing = False

    async def admit(self, *limits: tuple[PolicyID, str], silent: bool = False) -> bool:
        started = monotonic()
        keys = []
        args: list[int | str] = []
        active = []
        for policy_id, identity in limits:
            policy = POLICIES[policy_id]
            enforced = policy.required or policy_id in self.settings.rate_limit_enforce
            budget = self.settings.rate_limit_budgets.get(policy_id, policy.budget)
            interval = (budget.window * _SECOND_US + budget.rate - 1) // budget.rate
            keys.append(self.key(policy_id, identity))
            args.extend((interval, budget.burst, int(enforced)))
            active.append((policy_id, enforced, policy.fail_closed))
        try:
            retries = cast(list[int], await self.execute(BUCKETS, keys, args))
        except LimiterUnavailable:
            for policy_id, enforced, closed in active:
                self.observe(
                    policy_id,
                    "unavailable_closed" if enforced and closed else "unavailable_open",
                    started,
                )
            if any(enforced and closed for _, enforced, closed in active):
                if silent:
                    return False
                raise unavailable() from None
            return True
        retry_after = 0
        for (policy_id, enforced, _), seconds in zip(active, retries, strict=True):
            self.observe(
                policy_id,
                ("denied" if enforced else "would_deny")
                if seconds
                else "within_budget",
                started,
            )
            if seconds and enforced:
                retry_after = max(retry_after, seconds)
        if retry_after:
            if silent:
                return False
            raise limited(retry_after)
        return True


def get_limiter(request: Request | None) -> RateLimiter | None:
    app = request.scope.get("app") if request is not None else None
    limiter = getattr(app.state, "rate_limiter", None) if app is not None else None
    return limiter if isinstance(limiter, RateLimiter) else None


async def admit_identity(
    request: Request | None, policy: PolicyID, identity: str, *, silent: bool = False
) -> bool:
    limiter = get_limiter(request)
    return (
        await limiter.admit((policy, identity), silent=silent)
        if limiter
        else not silent
    )


async def admit_actor(request: Request | None, identity: str) -> None:
    limiter = get_limiter(request)
    if limiter is None or request is None:
        return
    route = request.scope.get("route")
    template = getattr(route, "path", None) or request.url.path
    cost = actor_cost(request.method, template)
    budgets: list[tuple[PolicyID, str]] = [("actor", identity)]
    if cost:
        budgets.append((cost, identity))
    if template == "/api/v1/auth/mfa/disable":
        budgets.append(("mfa_actor", identity))
    await limiter.admit(*budgets)


async def delay_recovery_response(request: Request) -> None:
    started = request.scope.get(_RECOVERY_STARTED, monotonic())
    await asyncio.sleep(max(0, RECOVERY_RESPONSE_FLOOR - (monotonic() - started)))


class RateLimitMiddleware:
    """Charge coarse source budgets before decoding bodies or solving challenges."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] == "OPTIONS":
            await self.app(scope, receive, send)
            return
        path = scope["path"].rstrip("/")
        route = (scope["method"], path)
        if not path.startswith("/api/v1/") or route in EXEMPT:
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        limiter = get_limiter(request)
        if limiter is None:
            await self.app(scope, receive, send)
            return
        source = canonical_client_ip(request, group_ipv6=True) or "unknown"
        recovery = route == ("POST", RECOVERY_PATH)
        budgets: list[tuple[PolicyID, str]] = [("capacity", "deployment")]
        if recovery:
            scope[_RECOVERY_STARTED] = monotonic()
        else:
            budgets.append(("source", source))
        policy = SOURCE_ROUTES.get(route)
        if policy:
            if policy in PASSWORD_WORK:
                budgets.append(("credential_capacity", "deployment"))
            budgets.append((policy, source))
        if route[0] in {"GET", "HEAD"} and (
            path in PUBLIC_SEARCH_PATHS
            or path.startswith("/api/v1/locations/network/")
            or path.startswith("/api/v1/public/resources/")
            and "/attachments/" in path
        ):
            budgets.append(("public_search", source))
        if route[0] in {"GET", "HEAD"} and path.startswith(CERTIFICATE_VERIFY_PREFIX):
            budgets.append(("certificate_verify", source))
        response: Response
        try:
            await limiter.admit(*budgets)
        except HTTPException as error:
            if recovery and error.status_code == 503:
                await delay_recovery_response(request)
                response = JSONResponse(
                    accepted_recovery().model_dump(mode="json"),
                    status_code=202,
                    headers={"Cache-Control": "no-store"},
                )
            else:
                response = JSONResponse(
                    {"detail": error.detail},
                    status_code=error.status_code,
                    headers=error.headers,
                )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
