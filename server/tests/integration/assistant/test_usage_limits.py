import asyncio
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import VimoModelPrice, get_settings
from app.modules.assistant.agent.runner import stream_agent
from app.modules.assistant.models import (
    AssistantConversationTurn,
    AssistantMonthlySpend,
    AssistantSettings,
    AssistantSpendReservation,
)
from app.modules.assistant.providers import ProviderConfig, stream_text
from app.modules.assistant.schemas import ChatMessage
from app.modules.assistant.services import memory, spending, usage
from app.modules.users.models import User
from tests.support.factories import make_user


@pytest.mark.asyncio
async def test_daily_limit_is_atomic_and_request_ids_survive_bhutan_midnight(
    integration_engine, monkeypatch
):
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"quota-{suffix}", email=f"quota-{suffix}@example.test")
    async with factory.begin() as db:
        db.add_all(
            [
                user,
                AssistantSettings(
                    id=1,
                    provider="ollama",
                    model="synthetic",
                    enabled=True,
                    daily_request_limit=1,
                ),
            ]
        )
    settings = get_settings()
    clock = datetime(2026, 11, 30, 17, 59, tzinfo=UTC)

    async def current_time(_db):
        return clock

    monkeypatch.setattr(usage, "database_now", current_time)

    async def accept(operation, request_id, payload=None):
        async with factory.begin() as db:
            return await usage.accept_operation(
                db,
                settings,
                user.id,
                operation,
                request_id,
                payload or {"input": "fixture"},
            )

    operations = ("chat", "shortlist_interpretation", "yvia_overview")
    requests = [uuid.uuid4() for _ in operations]
    try:
        results = await asyncio.gather(
            *(accept(op, rid) for op, rid in zip(operations, requests, strict=True)),
            return_exceptions=True,
        )
        accepted = [result for result in results if isinstance(result, tuple)]
        denied = [result for result in results if isinstance(result, HTTPException)]
        assert len(accepted) == 1 and len(denied) == 2
        assert all(
            error.status_code == 429
            and error.detail["code"] == "vimo_daily_quota"
            and error.detail["resets_at"] == "2026-12-01T00:00:00+06:00"
            for error in denied
        )
        for operation in operations:
            with pytest.raises(HTTPException) as exhausted:
                await accept(operation, uuid.uuid4())
            assert exhausted.value.detail["code"] == "vimo_daily_quota"
        key = accepted[0]
        with pytest.raises(HTTPException) as in_progress:
            await accept(key[1], key[2])
        assert in_progress.value.detail["code"] == "vimo_request_in_progress"
        await usage.finish_operation(key, factory)
        clock = datetime(2026, 11, 30, 18, 0, tzinfo=UTC)
        with pytest.raises(HTTPException) as completed:
            await accept(key[1], key[2])
        assert completed.value.detail["code"] == "vimo_request_finished"
        with pytest.raises(HTTPException) as conflict:
            await accept(key[1], key[2], {"input": "different"})
        assert conflict.value.detail["code"] == "vimo_request_conflict"
        assert await accept("chat", uuid.uuid4()) is not None
    finally:
        async with factory.begin() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id == user.id))


@pytest.mark.asyncio
async def test_spending_reserves_before_provider_and_retains_unknown_usage(
    integration_engine, monkeypatch
):
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    month = datetime(2026, 12, 1, tzinfo=UTC)
    next_month = datetime(2027, 1, 1, tzinfo=UTC)
    clock = month

    async def current_time(_db):
        return clock

    monkeypatch.setattr(spending, "database_now", current_time)
    price = VimoModelPrice(
        max_input_tokens=3072,
        max_output_tokens=2048,
        input_micros_per_million=1_000_000,
        output_micros_per_million=1_000_000,
    )
    settings = get_settings().model_copy(
        update={"vimo_openai_model_prices": {"synthetic": price}}
    )
    config = ProviderConfig(
        "openai", "synthetic", "https://provider.example/v1", "synthetic"
    )
    async with factory.begin() as db:
        db.add(
            AssistantSettings(
                id=1,
                provider="openai",
                model=config.model,
                enabled=True,
                monthly_budget_cents=1,
            )
        )
    started, finish = asyncio.Event(), asyncio.Event()
    calls = 0

    async def provider(_request):
        nonlocal calls
        calls += 1
        started.set()
        await finish.wait()
        return httpx.Response(
            200,
            text=(
                'data: {"type":"response.output_text.delta","delta":"ok"}\n\n'
                'data: {"type":"response.completed","response":{"usage":'
                '{"input_tokens":10,"output_tokens":20}}}\n\n'
            ),
        )

    async def invoke(client):
        with spending.budget_scope(settings, factory):
            return [
                chunk
                async for chunk in stream_text(
                    config,
                    [ChatMessage(role="user", content="Synthetic fixture")],
                    client,
                )
            ]

    async def total():
        async with factory() as db:
            return await spending.monthly_usage(db, month.date())

    try:
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
            first = asyncio.create_task(invoke(client))
            try:
                await asyncio.wait_for(started.wait(), 4)
                with pytest.raises(HTTPException) as exhausted:
                    await invoke(client)
                assert exhausted.value.detail["code"] == "vimo_monthly_budget"
                with spending.budget_scope(settings, factory):
                    with pytest.raises(HTTPException) as agent_denial:
                        _ = [
                            chunk
                            async for chunk in stream_agent(
                                config,
                                [ChatMessage(role="user", content="Hello")],
                                client,
                                HTTPAuthorizationCredentials(
                                    scheme="Bearer", credentials="synthetic"
                                ),
                                settings,
                            )
                        ]
                    assert agent_denial.value.detail["code"] == "vimo_monthly_budget"
                    with pytest.raises(HTTPException) as compaction_denial:
                        await memory.compact(
                            config,
                            client,
                            None,
                            [
                                AssistantConversationTurn(
                                    position=1, prompt="Hello", answer="Hi"
                                )
                            ],
                        )
                    assert (
                        compaction_denial.value.detail["code"] == "vimo_monthly_budget"
                    )
                assert calls == 1
                assert await total() == 5120
                first.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await first
                assert await total() == 5120
            finally:
                if not first.done():
                    first.cancel()
                    await asyncio.gather(first, return_exceptions=True)
            finish.set()
            async with factory.begin() as db:
                row = await db.get(AssistantSettings, 1)
                assert row is not None
                row.monthly_budget_cents = 2
            assert await invoke(client) == ["ok"]
            assert await total() == 5150
            async with factory.begin() as db:
                settled = await db.scalar(
                    select(AssistantSpendReservation.id).where(
                        AssistantSpendReservation.month == month.date(),
                        AssistantSpendReservation.settled_micros == 30,
                    )
                )
                assert settled is not None
                await spending.settle(db, settled, 99)
            assert await total() == 5150
            clock = next_month
            assert await invoke(client) == ["ok"]
            assert await total() == 5150
            async with factory() as db:
                assert await spending.monthly_usage(db, next_month.date()) == 30
    finally:
        async with factory.begin() as db:
            await db.execute(
                delete(AssistantSpendReservation).where(
                    AssistantSpendReservation.month.in_(
                        [month.date(), next_month.date()]
                    )
                )
            )
            await db.execute(
                delete(AssistantMonthlySpend).where(
                    AssistantMonthlySpend.month.in_([month.date(), next_month.date()])
                )
            )
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
