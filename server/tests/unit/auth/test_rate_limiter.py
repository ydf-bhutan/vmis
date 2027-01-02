import asyncio
from time import monotonic
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI, HTTPException, Request
from redis.exceptions import NoScriptError
from starlette.requests import ClientDisconnect
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.config import get_settings
from app.core.rate_limit import (
    RateLimiter,
    canonical_client_ip,
)
from app.modules.notifications.routers.notifications import NotificationStreamResponse

pytestmark = pytest.mark.asyncio


async def test_no_blind_write_retry_and_circuit_recovers():
    redis = AsyncMock()
    redis.evalsha.side_effect = TimeoutError
    limiter = RateLimiter(redis, get_settings(), "synthetic-hmac-key")
    with pytest.raises(HTTPException, match="503"):
        await limiter.admit(("password_source", "192.0.2.1"))
    # One slow command rejects its own request without opening the circuit.
    redis.evalsha.assert_awaited_once()
    assert limiter.retry_at == 0
    assert await limiter.admit(("source", "192.0.2.1"))
    assert not await limiter.admit(
        ("recovery_recipient", "sample@example.org"), silent=True
    )
    assert limiter.retry_at > monotonic()
    assert await limiter.admit(("source", "192.0.2.1"))
    assert redis.evalsha.await_count == 3
    redis.eval.assert_not_awaited()
    limiter.retry_at = monotonic() - 1
    redis.evalsha.side_effect = NoScriptError("synthetic cache loss")
    redis.eval.return_value = [0]
    assert await limiter.admit(("password_source", "192.0.2.1"))
    redis.eval.assert_awaited_once()
    assert limiter.retry_at == 0
    assert limiter.failures == 0


async def test_command_deadline_includes_script_cache_fallback():
    async def stalled(*args):
        await asyncio.Future()

    redis = AsyncMock()
    redis.evalsha.side_effect = NoScriptError()
    redis.eval.side_effect = stalled
    settings = get_settings().model_copy(update={"rate_limit_timeout_ms": 20})
    limiter = RateLimiter(redis, settings, "synthetic-hmac-key")
    with pytest.raises(HTTPException, match="503"):
        await asyncio.wait_for(limiter.admit(("password_source", "192.0.2.1")), 1)
    redis.eval.assert_awaited_once()


async def test_notification_cleanup_on_disconnect_before_first_event():
    async def events():
        pytest.fail("The client disconnected before streaming headers were sent")
        yield ""

    cleanup = AsyncMock()
    response = NotificationStreamResponse(events(), cleanup)
    with pytest.raises(ClientDisconnect):
        await response(
            {"type": "http", "asgi": {"spec_version": "2.4"}},
            AsyncMock(),
            AsyncMock(side_effect=OSError),
        )
    cleanup.assert_awaited_once()


@pytest.mark.parametrize(
    ("peer", "forwarded", "expected"),
    [
        ("192.0.2.23", "192.0.2.88", "192.0.2.23"),
        ("192.0.2.10", "192.0.2.88, 192.0.2.23", "192.0.2.23"),
        ("192.0.2.10", "192.0.2.88, ::ffff:192.0.2.23, 192.0.2.11", "192.0.2.23"),
        ("192.0.2.10", "2001:DB8:beef::cafe", "2001:db8:beef::/64"),
        ("192.0.2.10", "2001:db8:beef::dead", "2001:db8:beef::/64"),
        ("192.0.2.10", "bogus", None),
        ("192.0.2.10", "fe80::1%eth0", None),
        ("unix-socket", "192.0.2.88", None),
    ],
)
async def test_source_identity_uses_trusted_asgi_address(peer, forwarded, expected):
    app = FastAPI()

    @app.get("/")
    async def source(request: Request):
        return canonical_client_ip(request, group_ipv6=True)

    proxy = ProxyHeadersMiddleware(app, trusted_hosts="192.0.2.10,192.0.2.11")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=proxy, client=(peer, 5900)),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/",
            headers={
                "X-Forwarded-For": forwarded,
                "X-Real-IP": "192.0.2.99",
            },
        )
    assert response.json() == expected
