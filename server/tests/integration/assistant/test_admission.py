"""Opt-in checks against an explicitly isolated local Redis instance."""

import asyncio
import os
import uuid
from urllib.parse import urlsplit

import pytest
from redis.asyncio import Redis

from app.modules.assistant.services import admission


@pytest.mark.asyncio
async def test_shared_limits_and_stale_lease_release(monkeypatch):
    url = os.environ.get("TEST_VIMO_REDIS_URL")
    if not url:
        pytest.skip("Set TEST_VIMO_REDIS_URL to an isolated local Redis instance")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "redis"
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.port != 56379
    ):
        pytest.fail("TEST_VIMO_REDIS_URL must use the isolated local port 56379")
    redis = Redis.from_url(url, socket_timeout=2)
    other_worker = Redis.from_url(url, socket_timeout=2)
    namespace = "vimo-test-" + uuid.uuid4().hex
    users = [uuid.uuid4() for _ in range(40)]
    try:
        results = await asyncio.gather(
            *(
                admission.acquire(
                    redis if index % 2 else other_worker, namespace, user, 5
                )
                for index, user in enumerate(users)
            )
        )
        leases = [lease for lease, _ in results if lease]
        assert len(leases) == 5
        assert all(
            message == "Vimo is busy. Please try again shortly."
            for lease, message in results
            if lease is None
        )
        winner = users[next(i for i, (lease, _) in enumerate(results) if lease)]
        duplicate, reason = await admission.acquire(redis, namespace, winner, 5)
        assert duplicate is None and reason == "A response is already in progress."
        await asyncio.gather(*(admission.release(redis, lease) for lease in leases))
        monkeypatch.setattr(admission, "LEASE_SECONDS", 1)
        old, _ = await admission.acquire(redis, namespace, winner, 5)
        assert old is not None
        await asyncio.sleep(1.2)
        new, _ = await admission.acquire(redis, namespace, winner, 5)
        assert new is not None
        await admission.release(redis, old)
        blocked, _ = await admission.acquire(redis, namespace, winner, 5)
        assert blocked is None
        await admission.release(redis, new)
    finally:
        await redis.delete(
            f"{namespace}:{{vimo-streams}}:active",
            *(f"{namespace}:{{vimo-streams}}:user:{user}" for user in users),
        )
        await redis.aclose()
        await other_worker.aclose()
