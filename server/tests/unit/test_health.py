import asyncio

import pytest

from app.core import health
from app.core.config import Settings
from app.core.health import Probe

pytestmark = pytest.mark.asyncio


async def test_concurrent_health_calls_share_one_check_until_it_expires():
    calls = 0

    async def check():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return {"status": calls}

    probe = Probe()
    results = await asyncio.gather(*(probe.get(check) for _ in range(20)))
    assert calls == 1
    assert all(result == {"status": 1} for result in results)
    probe.expires_at = 0
    assert await probe.get(check) == {"status": 2}


async def test_failed_check_is_not_cached():
    async def broken():
        raise RuntimeError

    async def working():
        return {"status": "healthy"}

    probe = Probe()
    with pytest.raises(RuntimeError):
        await probe.get(broken)
    assert await probe.get(working) == {"status": "healthy"}


@pytest.mark.parametrize(
    "missing,delivery,status",
    [
        (None, b"healthy", "healthy"),
        (None, None, "stale"),
        ("maintenance-healthy", b"healthy", "stale"),
        (None, b"failing", "failing"),
        ("tick-healthy", b"healthy", "stale"),
        ("tick-email-critical-healthy", b"healthy", "stale"),
        ("tick-email-healthy", b"failing", "stale"),
        ("knowledge-healthy", b"healthy", "stale"),
    ],
)
async def test_worker_health_covers_every_worker(
    monkeypatch, missing, delivery, status
):
    class HealthRedis:
        async def get(self, key):
            name = key.removeprefix("vmis:")
            if name == "tick-email-delivery":
                return delivery
            return None if name == missing else b"1"

        async def aclose(self):
            pass

    monkeypatch.setattr(health.Redis, "from_url", lambda *a, **k: HealthRedis())
    settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://local:local@127.0.0.1/vmis",
        jwt_secret_key="synthetic-key-that-is-at-least-32-characters",
        notifications_enabled=True,
        notification_namespace="vmis",
    )
    result = await health.check_worker(settings)
    assert result["status"] == status
    monkeypatch.setattr(health, "worker_probe", Probe())
    response = await health.worker(settings)
    assert response.status_code == (200 if status == "healthy" else 503)
