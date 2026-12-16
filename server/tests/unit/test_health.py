import asyncio

import pytest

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
