"""Concurrent API streams against disposable PostgreSQL and Redis."""

import asyncio
import os
import socket
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import urlsplit

import httpx
import pytest
import uvicorn
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.main import app
from app.modules.assistant.agent import model as agent_model
from app.modules.assistant.agent import runner as agent_runner
from app.modules.assistant.models import AssistantSettings
from app.modules.assistant.routers import chat as router
from app.modules.assistant.services import streaming
from app.modules.users.models import User
from tests.support.factories import make_user


@pytest.mark.asyncio
async def test_concurrent_streams_respect_shared_capacity(
    integration_engine, monkeypatch
):
    url = os.environ.get("TEST_VIMO_REDIS_URL")
    if not url:
        pytest.skip("Set TEST_VIMO_REDIS_URL to isolated Redis")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "redis"
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.port != 56379
    ):
        pytest.fail("Use isolated local Redis on port 56379")
    redis = Redis.from_url(url, socket_timeout=2)
    namespace = "vimo-test-" + uuid.uuid4().hex
    settings = get_settings().model_copy(
        update={
            "vimo_openai_api_key": SecretStr("synthetic"),
            "vimo_max_active_streams": 3,
            "vimo_stream_namespace": namespace,
        }
    )
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    users = [
        make_user(
            username=f"load-{uuid.uuid4().hex[:12]}",
            email=f"{uuid.uuid4().hex}@example.test",
        )
        for _ in range(12)
    ]
    async with factory() as db:
        db.add_all(users)
        db.add(
            AssistantSettings(
                id=1, version=1, provider="openai", model="synthetic", enabled=True
            )
        )
        await db.commit()
    identities = {str(user.id): user.id for user in users}
    started = 0
    ready, finish, first_received = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def fake_user(credentials, db, config, request=None):
        return SimpleNamespace(id=identities[credentials.credentials])

    async def fake_provider(config, messages, client):
        nonlocal started
        started += 1
        if started == 3:
            ready.set()
        yield "first"
        await finish.wait()
        yield " last"

    monkeypatch.setattr(router, "get_settings", lambda: settings)
    monkeypatch.setattr(router, "get_session_factory", lambda: factory)
    monkeypatch.setattr(router, "get_current_user", fake_user)
    monkeypatch.setattr(agent_model, "stream_text", fake_provider)
    monkeypatch.setattr(agent_runner, "build_model", agent_model.VimoChatModel)
    monkeypatch.setattr(agent_runner, "build_tools", lambda *_: [])
    monkeypatch.setattr(
        streaming,
        "load_agent_access",
        AsyncMock(return_value=streaming.AgentAccess(frozenset(), frozenset(), False)),
    )
    monkeypatch.setattr(
        app.state,
        "assistant_runtime",
        SimpleNamespace(redis=redis, http=None),
        raising=False,
    )
    tasks = []
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(128)
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
    server_task = asyncio.create_task(server.serve(sockets=[listener]))
    try:
        while not server.started:
            if server_task.done():
                await server_task
                raise RuntimeError("Test server failed to start")
            await asyncio.sleep(0.01)
        async with httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{port}", trust_env=False
        ) as client:

            async def send(user):
                return await client.post(
                    "/api/v1/assistant/chat/stream",
                    headers={"Authorization": f"Bearer {user.id}"},
                    json={"messages": [{"role": "user", "content": "Hello"}]},
                )

            async def receive_stream(user):
                frames = []
                async with client.stream(
                    "POST",
                    "/api/v1/assistant/chat/stream",
                    headers={"Authorization": f"Bearer {user.id}"},
                    json={"messages": [{"role": "user", "content": "Hello"}]},
                ) as response:
                    async for line in response.aiter_lines():
                        frames.append(line)
                        if '"text": "first"' in line:
                            first_received.set()
                return "\n".join(frames)

            tasks = [asyncio.create_task(receive_stream(user)) for user in users[:3]]
            await asyncio.wait_for(ready.wait(), 10)
            await asyncio.wait_for(first_received.wait(), 10)
            assert not finish.is_set()
            rejected = await asyncio.gather(*(send(user) for user in users[3:]))
            assert all("Vimo is busy" in result.text for result in rejected)
            duplicate = await send(users[0])
            assert "already in progress" in duplicate.text
            assert started == 3
            tasks[2].cancel()
            await asyncio.gather(tasks[2], return_exceptions=True)
            async with asyncio.timeout(5):
                while await redis.zcard(f"{namespace}:{{vimo-streams}}:active") != 2:
                    await asyncio.sleep(0.05)
            finish.set()
            completed = await asyncio.gather(*tasks[:2])
            assert all(
                "event: done" in result and '"text": " last"' in result
                for result in completed
            )
            assert await redis.zcard(f"{namespace}:{{vimo-streams}}:active") == 0
    finally:
        finish.set()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        server.should_exit = True
        await asyncio.wait_for(server_task, 10)
        listener.close()
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id.in_(identities.values())))
            await db.commit()
        await redis.delete(
            f"{namespace}:{{vimo-streams}}:active",
            *(
                f"{namespace}:{{vimo-streams}}:user:{identifier}"
                for identifier in identities
            ),
        )
        await redis.aclose()
