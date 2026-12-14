"""Opt-in checks against an explicitly isolated local Redis instance."""

import asyncio
import os
import uuid
from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import urlsplit

import pytest
from fastapi import HTTPException
from redis.asyncio import Redis

from app.core.config import get_settings
from app.modules.assistant.services import admission
from app.modules.reports import vimo
from app.modules.reports.yvia_period import PeriodKey
from app.modules.volunteer_shortlists import agent, intent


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


@pytest.mark.asyncio
async def test_chat_shortlist_and_draft_share_admission_and_release_slots(monkeypatch):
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
    namespace = "vimo-test-" + uuid.uuid4().hex
    settings = get_settings().model_copy(
        update={"vimo_stream_namespace": namespace, "vimo_max_active_streams": 1}
    )
    chat_user, report_user, shortlist_user = (uuid.uuid4() for _ in range(3))
    key = PeriodKey(
        organization_id=uuid.uuid4(),
        date_from=date(2026, 1, 1),
        date_to=date(2026, 1, 31),
    )
    monkeypatch.setattr(vimo, "require_capability", AsyncMock())
    provider_config = SimpleNamespace(model="fixture", provider="ollama")
    monkeypatch.setattr(
        vimo, "active_provider", AsyncMock(return_value=(provider_config, 1))
    )
    monkeypatch.setattr(
        agent, "active_provider", AsyncMock(return_value=(provider_config, 1))
    )
    monkeypatch.setattr(vimo, "consume_request", AsyncMock())
    monkeypatch.setattr(vimo, "admitted_operation", lambda *_: nullcontext())
    monkeypatch.setattr(
        vimo,
        "read_period",
        AsyncMock(
            return_value=SimpleNamespace(
                actions=["save"],
                version=1,
                evidence=SimpleNamespace(
                    activities=[
                        SimpleNamespace(
                            total=1, shared=False, outcomes=True, annexes=True
                        )
                    ],
                    missing_reports=0,
                    new_volunteers=0,
                    new_coordinators=0,
                ),
            )
        ),
    )
    started, closed = asyncio.Event(), asyncio.Event()
    shortlist_calls = 0

    async def draft_provider(*_args, **_kwargs):
        started.set()
        try:
            await asyncio.Future()
            yield ""
        finally:
            closed.set()

    async def shortlist_provider(*_args, **_kwargs):
        nonlocal shortlist_calls
        shortlist_calls += 1
        if shortlist_calls == 1:
            raise TimeoutError
        yield '{"outcome":"clarify"}'

    monkeypatch.setattr(vimo, "stream_text", draft_provider)
    monkeypatch.setattr(intent, "stream_text", shortlist_provider)
    async with (
        Redis.from_url(url, socket_timeout=2) as chat_redis,
        Redis.from_url(url, socket_timeout=2) as draft_redis,
        Redis.from_url(url, socket_timeout=2) as shortlist_redis,
    ):

        async def draft():
            db = AsyncMock()
            db.get.return_value = None
            return await vimo.draft_overview(
                db,
                SimpleNamespace(user_id=report_user, permissions=set()),
                key,
                None,
                settings,
                SimpleNamespace(redis=draft_redis, http=None),
                None,
            )

        async def shortlist():
            context = agent.Context(
                AsyncMock(),
                SimpleNamespace(user_id=shortlist_user),
                "volunteer",
                settings,
                SimpleNamespace(redis=shortlist_redis, http=None),
            )
            return await agent.propose(
                {"request": intent.IntentRequest(request="Find volunteers")},
                SimpleNamespace(context=context),
            )

        lease, _ = await admission.acquire(chat_redis, namespace, chat_user, 1)
        assert lease
        try:
            for operation in (draft, shortlist):
                with pytest.raises(HTTPException, match="Vimo is busy") as denied:
                    await operation()
                assert denied.value.status_code == 503
            assert not started.is_set() and shortlist_calls == 0
        finally:
            await admission.release(chat_redis, lease)
        task = asyncio.create_task(draft())
        try:
            await asyncio.wait_for(started.wait(), 3)
            assert (await admission.acquire(chat_redis, namespace, chat_user, 1))[
                0
            ] is None
            with pytest.raises(HTTPException, match="Vimo is busy"):
                await shortlist()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        assert closed.is_set()
        with pytest.raises(HTTPException, match="could not interpret"):
            await shortlist()
        assert (await shortlist())["proposal"].outcome == "clarify"
        assert await chat_redis.zcard(f"{namespace}:{{vimo-streams}}:active") == 0
