import asyncio
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from kombu import Connection, Exchange, Queue
from pydantic import SecretStr
from redis.asyncio import Redis
from redis.exceptions import NoPermissionError

from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.core.rate_limit_policies import Budget
from app.core.read_cache import ReadCache
from app.integrations.celery import celery_app
from app.modules.assistant.services.admission import acquire, release
from app.modules.notifications import tasks
from app.modules.notifications.services.scheduler import (
    SCHEDULED_QUEUES,
    enqueue_tick,
    scheduler_redis,
)
from app.modules.notifications.services.stream_leases import NotificationLease
from tests.support.rate_limits import limiter_settings, redis_test_url

pytestmark = pytest.mark.asyncio


async def test_healthy_pool_handles_concurrent_admission_within_deadline():
    settings = limiter_settings().model_copy(update={"rate_limit_max_connections": 1})
    limiter = RateLimiter.from_settings(settings)
    assert limiter
    try:
        assert await limiter.admit(("password_source", "203.0.113.1"))
        decisions = await asyncio.gather(
            *(
                limiter.admit(("password_source", f"203.0.113.{i}"), silent=True)
                for i in range(2, 10)
            )
        )
        assert all(decisions)
        assert limiter.retry_at == 0
    finally:
        await limiter.close()


async def test_pool_wait_is_bounded_by_limiter_deadline():
    settings = limiter_settings().model_copy(
        update={"rate_limit_max_connections": 1, "rate_limit_timeout_ms": 90}
    )
    limiter = RateLimiter.from_settings(settings)
    assert limiter
    pool = limiter.redis.connection_pool
    try:
        connection = await pool.get_connection()
        try:
            with pytest.raises(HTTPException, match="503"):
                await asyncio.wait_for(
                    limiter.admit(("password_source", "203.0.113.1")), timeout=1
                )
        finally:
            await pool.release(connection)
    finally:
        await limiter.close()


async def test_two_pools_share_atomic_burst_refill_and_ttl():
    settings = limiter_settings(
        {
            "password_source": Budget(rate=4, window=1, burst=4),
            "password_account": Budget(rate=20, window=10, burst=20),
        }
    )
    first = RateLimiter.from_settings(settings)
    second = RateLimiter.from_settings(settings)
    assert first and second
    source = ("password_source", "203.0.113.22")
    account = ("password_account", "person@example.com")
    key = first.key(*source)
    assert "203.0.113.22" not in key
    assert "person@example.com" not in first.key(*account)
    try:

        async def attempt(index):
            limiter = (first, second)[index % 2]
            return await limiter.admit(source, account, silent=True)

        assert sum(await asyncio.gather(*(attempt(i) for i in range(15)))) == 4
        assert 0 < await first.redis.pttl(key) <= 1001
        account_state = await first.redis.get(first.key(*account))
        for _ in range(3):
            with pytest.raises(HTTPException) as denied:
                await second.admit(source, account)
            assert denied.value.status_code == 429
            assert denied.value.headers == {
                "Retry-After": "1",
                "Cache-Control": "no-store",
            }
        assert await first.redis.get(first.key(*account)) == account_state
        await asyncio.sleep(0.27)
        assert await second.admit(source, account)
        await asyncio.sleep(1.03)
        assert await first.redis.pttl(key) == -2
    finally:
        await first.close()
        await second.close()


async def test_notification_global_and_actor_leases_across_pools():
    settings = limiter_settings().model_copy(
        update={"notification_max_streams": 2, "notification_max_streams_per_user": 1}
    )
    first = RateLimiter.from_settings(settings)
    second = RateLimiter.from_settings(settings)
    assert first and second
    user = uuid4()
    leases = []
    try:
        lease = await NotificationLease.acquire(first, user)
        leases.append(lease)
        assert 0 < await first.redis.pttl(lease.keys[1]) <= 45_000
        with pytest.raises(HTTPException, match="429"):
            await NotificationLease.acquire(second, user)
        leases.append(await NotificationLease.acquire(second, uuid4()))
        with pytest.raises(HTTPException, match="429"):
            await NotificationLease.acquire(first, uuid4())
        assert await lease.renew()
        await lease.release()
        replacement = await NotificationLease.acquire(second, user)
        leases.append(replacement)
        assert not await lease.renew()
        await lease.release()
        assert await replacement.renew()
        # Simulate volatile state loss without affecting another test's keys.
        await first.redis.delete(*replacement.keys)
        assert not await replacement.renew()
    finally:
        for lease in leases:
            await lease.release()
        await first.close()
        await second.close()


async def test_shadow_denial_charges_only_available_budgets():
    settings = limiter_settings(
        {
            "capacity": Budget(rate=1, window=60, burst=3),
            "source": Budget(rate=1, window=60, burst=1),
        }
    )
    settings = settings.model_copy(
        update={"rate_limit_enforce": settings.rate_limit_enforce - {"source"}}
    )
    limiter = RateLimiter.from_settings(settings)
    assert limiter
    source = ("source", "203.0.113.12")
    deployment = ("capacity", "deployment")
    try:
        assert await limiter.admit(deployment, source)
        initial_source = await limiter.redis.get(limiter.key(*source))
        for _ in range(2):
            assert await limiter.admit(deployment, source)
        assert not await limiter.admit(deployment, source, silent=True)
        assert await limiter.redis.get(limiter.key(*source)) == initial_source
        assert limiter.stats[("source", "would_deny")].count == 3
    finally:
        await limiter.close()


async def test_production_acl_for_limiter_broker_cache_and_streams():
    shared_url = redis_test_url("TEST_RATE_LIMIT_ACL_SHARED_URL", 56380)
    limit_url = redis_test_url("TEST_RATE_LIMIT_ACL_URL", 56380)
    settings = get_settings().model_copy(
        update={
            "app_env": "production",
            "redis_url": SecretStr(shared_url),
            "rate_limit_redis_url": SecretStr(limit_url),
            "rate_limit_hmac_key": SecretStr(uuid4().hex),
            "notification_namespace": "vmis",
            "vimo_stream_namespace": "vmis",
        }
    )
    limiter = RateLimiter.from_settings(settings)
    assert limiter
    cache = ReadCache.from_settings(settings)
    identity = uuid4()
    try:
        async with Redis.from_url(shared_url) as shared:
            info = await shared.info("memory")
            assert info["maxmemory_policy"] == "noeviction"
            assert info["maxmemory"] > 0
            assert (await shared.info("server"))["redis_version"].startswith("8.")
            assert (await shared.info("persistence"))["aof_enabled"] == 1
            assert await limiter.admit(("password_source", str(identity)))
            with pytest.raises(NoPermissionError):
                await shared.get(limiter.key("password_source", str(identity)))
            with pytest.raises(NoPermissionError):
                await limiter.redis.get("vmis:tick-healthy")
            with pytest.raises(NoPermissionError):
                await limiter.redis.publish("vmis:notifications:x", "test")
            with pytest.raises(NoPermissionError):
                await shared.publish("unrelated:channel", "test")
            legacy = f"vmis:auth:password-recovery:ip:{identity.hex}"
            assert (
                await shared.eval(
                    "local n = redis.call('INCR', KEYS[1]); redis.call('EXPIRE', KEYS[1], 10); return n",
                    1,
                    legacy,
                )
                == 1
            )
            stream = await NotificationLease.acquire(limiter, identity)
            assert await stream.renew()
            await stream.release()
            vimo, reason = await acquire(
                shared, settings.vimo_stream_namespace, identity, 50
            )
            assert vimo is not None and reason is None
            await release(shared, vimo)
            key = f"vmis:read-cache:{{{cache.namespace}:test:{identity.hex}:v1}}"
            assert await cache.redis.set(key, "synthetic", ex=10)
            assert await cache.redis.get(key) == b"synthetic"
            await cache.redis.delete(key)
            topic = f"vmis:notifications:{identity}"
            async with shared.pubsub() as subscriber:
                await subscriber.subscribe(topic)
                await subscriber.get_message(timeout=1)
                assert await shared.publish(topic, "changed") == 1
                assert (await subscriber.get_message(timeout=1))["data"] == b"changed"
            # Redis ACLs match PSUBSCRIBE patterns exactly. Kombu uses these
            # patterns for the Celery pidbox and worker event exchange.
            async with shared.pubsub() as subscriber:
                control = "vmis:celery:/0.celery.pidbox"
                events = "vmis:celery:/0.celeryev/worker.*"
                await subscriber.psubscribe(control, events)
                for _ in (control, events):
                    assert (await subscriber.get_message(timeout=1))[
                        "type"
                    ] == "psubscribe"
                assert await shared.publish(control, "synthetic") == 1
                assert (await subscriber.get_message(timeout=1))["data"] == b"synthetic"
        await asyncio.to_thread(check_broker, shared_url, identity.hex)
    finally:
        await limiter.close()
        await cache.close()


@pytest.mark.parametrize("task", SCHEDULED_QUEUES)
async def test_production_acl_allows_scheduled_tasks(task, monkeypatch):
    shared_url = redis_test_url("TEST_RATE_LIMIT_ACL_SHARED_URL", 56380)
    settings = get_settings().model_copy(
        update={
            "redis_url": SecretStr(shared_url),
            "notification_namespace": "vmis",
            "notifications_enabled": True,
        }
    )
    monkeypatch.setattr(tasks, "get_settings", lambda: settings)
    monkeypatch.setattr(tasks, "get_session_factory", Mock(side_effect=RuntimeError))
    queue = SCHEDULED_QUEUES[task]
    celery = Mock()
    with scheduler_redis(settings) as redis:
        assert await asyncio.to_thread(enqueue_tick, redis, celery, settings, task)
        celery.send_task.assert_called_once()
        work = AsyncMock()
        await tasks.run_scheduled(queue, work)
        work.assert_awaited_once()
        assert not redis.exists(f"vmis:{queue}:scheduled", f"vmis:{queue}:running")
        if queue == "notifications":
            assert redis.exists("vmis:email:backlog-check")


def check_broker(url: str, suffix: str) -> None:
    name = f"vmis.acl-test-{suffix}"
    exchange = Exchange(name, type="direct", auto_delete=True)
    queue = Queue(name, exchange=exchange, routing_key=name, auto_delete=True)
    with (
        Connection(
            url, transport_options=celery_app.conf.broker_transport_options
        ) as connection,
        connection.channel() as channel,
    ):
        bound = queue.bind(channel)
        bound.declare()
        try:
            connection.Producer(channel).publish(
                {"job_id": suffix},
                exchange=exchange,
                routing_key=name,
                declare=[bound],
                serializer="json",
            )
            message = bound.get(accept=["json"])
            assert message is not None and message.payload == {"job_id": suffix}
            message.ack()
        finally:
            bound.delete()
