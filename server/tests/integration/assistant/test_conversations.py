import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.modules.assistant import router
from app.modules.assistant.agent import runner, tools
from app.modules.assistant.guidance import search
from app.modules.assistant.models import (
    AssistantConversation,
    AssistantConversationTurn,
    AssistantSettings,
)
from app.modules.assistant.providers import ProviderConfig, ProviderError, ThinkingDelta
from app.modules.assistant.schemas import PersistentChatRequest
from app.modules.assistant.services import conversations, memory, streaming
from app.modules.auth.services.security import create_access_token
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User
from tests.support.factories import make_user


@pytest.fixture
def accounts():
    return [
        make_user(username=f"vimo-{key}", email=f"vimo-{key}@example.test")
        for key in (uuid.uuid4().hex[:10], uuid.uuid4().hex[:10])
    ]


@pytest.mark.asyncio
async def test_reporting_chat_uses_live_sources_and_rechecks_history(
    api_client, integration_engine, accounts, monkeypatch
):
    owner, _ = accounts
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    async with factory() as db:
        role_id = await db.scalar(select(Role.id).where(Role.code == "ADMIN"))
        assert role_id is not None
        db.add(owner)
        await db.flush()
        db.add(UserRole(user_id=owner.id, role_id=role_id))
        db.add(
            AssistantSettings(
                id=1,
                provider="ollama",
                model="fixture",
                enabled=True,
                disabled_capabilities=["reporting"],
            )
        )
        await db.commit()

    async def request_db():
        async with factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
    for module in (router, streaming, tools):
        monkeypatch.setattr(module, "get_session_factory", lambda: factory)
    config = ProviderConfig(
        "compatible", "fixture", "https://provider.example/v1", "synthetic"
    )
    monkeypatch.setattr(router, "active_provider", AsyncMock(return_value=(config, 1)))
    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    calls = []

    def handle(request):
        calls.append(json.loads(request.content))
        if len(calls) == 1:
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "report_lookup",
                        "type": "function",
                        "function": {
                            "name": "read_vmis_reports",
                            "arguments": '{"dataset":"activity"}',
                        },
                    }
                ],
            }
            finish = "tool_calls"
        else:
            tool_reply = next(
                message
                for message in calls[-1]["messages"]
                if message["role"] == "tool"
            )
            facts = json.loads(tool_reply["content"])
            assert facts["totals"]["total_events"] == 0
            assert facts["filters"]["date_from"] == "2090-01-01"
            delta = {"content": "There are no events in the selected period."}
            finish = "stop"
        frames = [
            {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
        ]
        return httpx.Response(
            200,
            content="".join("data: " + json.dumps(frame) + "\n\n" for frame in frames)
            + "data: [DONE]\n\n",
            headers={"content-type": "text/event-stream"},
        )

    conversation_id = uuid.uuid4()
    headers = {
        "Authorization": f"Bearer {create_access_token(owner.id, get_settings(), auth_version=0)}"
    }
    try:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handle)
        ) as provider_http:
            with monkeypatch.context() as provider_patch:
                provider_patch.setattr(
                    app.state.assistant_runtime, "http", provider_http
                )
                payload = {
                    "conversation_id": str(conversation_id),
                    "turn_id": str(uuid.uuid4()),
                    "create": True,
                    "content": "How many events are in this period?",
                    "report_context": {
                        "dataset": "activity",
                        "date_from": "2090-01-01",
                        "date_to": "2090-01-31",
                    },
                }
                paused = await api_client.post(
                    "/api/v1/assistant/chat/stream", headers=headers, json=payload
                )
                assert "Vimo reporting is unavailable" in paused.text
                assert not calls
                async with factory() as db:
                    settings_row = await db.get(AssistantSettings, 1)
                    assert settings_row is not None
                    settings_row.disabled_capabilities = []
                    await db.commit()
                response = await api_client.post(
                    "/api/v1/assistant/chat/stream", headers=headers, json=payload
                )
        assert "event: done" in response.text, response.text
        assert (
            "/dashboard/reports/events?period=monthly&date_from=2090-01-01"
            in response.text
        )
        url = f"/api/v1/assistant/conversations/{conversation_id}/turns"
        saved = (await api_client.get(url, headers=headers)).json()["data"]["items"][0]
        assert saved["answer"].startswith("There are no events")
        async with factory() as db:
            base_role_id = await db.scalar(select(Role.id).where(Role.code == "USER"))
            assigned_role = await db.get(UserRole, (owner.id, role_id))
            assert base_role_id is not None and assigned_role is not None
            assigned_role.role_id = base_role_id
            await db.commit()
        restricted = (await api_client.get(url, headers=headers)).json()["data"][
            "items"
        ][0]
        assert restricted["status"] == "restricted"
        assert restricted["answer"] is None
        assert len(calls) == 2
    finally:
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id == owner.id))
            await db.commit()


@pytest.mark.asyncio
async def test_shortlisting_capability_is_saved_and_rechecked(
    api_client, integration_engine, accounts, monkeypatch
):
    owner, _ = accounts
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    async with factory() as db:
        db.add(owner)
        db.add(
            AssistantSettings(
                id=1,
                provider="ollama",
                model="fixture",
                enabled=True,
                daily_request_limit=1,
            )
        )
        await db.commit()

    async def request_db():
        async with factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
    monkeypatch.setattr(router, "get_session_factory", lambda: factory)
    monkeypatch.setattr(streaming, "get_session_factory", lambda: factory)
    monkeypatch.setattr(
        router,
        "active_provider",
        AsyncMock(
            return_value=(
                ProviderConfig("ollama", "fixture", "http://127.0.0.1", None),
                1,
            )
        ),
    )
    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    monkeypatch.setattr(runner, "can_shortlist", AsyncMock(return_value=True))
    permission_codes = AsyncMock(
        return_value={"volunteers.read_scoped", "assistant.shortlisting.use"}
    )
    monkeypatch.setattr(conversations, "get_user_permission_codes", permission_codes)

    conversation_id = uuid.uuid4()
    headers = {
        "Authorization": f"Bearer {create_access_token(owner.id, get_settings(), auth_version=0)}"
    }
    try:
        result = await api_client.post(
            "/api/v1/assistant/chat/stream",
            headers=headers,
            json={
                "conversation_id": str(conversation_id),
                "turn_id": str(uuid.uuid4()),
                "create": True,
                "content": "Pick two volunteers with at least 20 hours.",
            },
        )
        assert (
            'event: capability\ndata: {"name": "volunteer_shortlisting"}' in result.text
        )
        assert "event: done" in result.text
        exhausted = await api_client.post(
            "/api/v1/assistant/chat/stream",
            headers=headers,
            json={
                "conversation_id": str(conversation_id),
                "turn_id": str(uuid.uuid4()),
                "create": False,
                "content": "Follow up",
            },
        )
        assert '"code": "vimo_daily_quota"' in exhausted.text
        assert '"resets_at"' in exhausted.text
        assert "event: start" not in exhausted.text
        url = f"/api/v1/assistant/conversations/{conversation_id}/turns"
        saved = await api_client.get(url, headers=headers)
        assert (
            saved.json()["data"]["items"][0]["capability"] == "volunteer_shortlisting"
        )
        permission_codes.return_value = {"volunteers.read_scoped"}
        restricted = await api_client.get(url, headers=headers)
        assert restricted.json()["data"]["items"][0]["capability"] is None
        assert restricted.json()["data"]["items"][0]["answer"]
        permission_codes.return_value.add("assistant.shortlisting.use")
        async with factory() as db:
            row = await db.get(AssistantSettings, 1)
            assert row is not None
            row.disabled_capabilities = ["shortlisting"]
            await db.commit()
        paused = await api_client.get(url, headers=headers)
        assert paused.json()["data"]["items"][0]["capability"] is None
    finally:
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id == owner.id))
            await db.commit()


@pytest.mark.asyncio
async def test_saved_stream_reopens_compacts_and_revokes_evidence(
    api_client, integration_engine, accounts, monkeypatch, caplog
):
    owner, outsider = accounts
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    async with factory() as db:
        db.add_all(accounts)
        db.add(
            AssistantSettings(id=1, provider="ollama", model="fixture", enabled=True)
        )
        await db.commit()

    async def request_db():
        async with factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
    config = ProviderConfig("ollama", "fixture", "http://127.0.0.1", None)
    monkeypatch.setattr(router, "get_session_factory", lambda: factory)
    monkeypatch.setattr(streaming, "get_session_factory", lambda: factory)
    monkeypatch.setattr(router, "active_provider", AsyncMock(return_value=(config, 1)))
    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    granted = True
    guide = next(guide for guide in search.GUIDES if guide.permissions)

    async def permissions(*_):
        return {*guide.permissions, "assistant.guidance.use"} if granted else set()

    monkeypatch.setattr(conversations, "get_user_permission_codes", permissions)

    async def summarize(*_):
        if summary_model.ainvoke.await_count == 1:
            await asyncio.sleep(0.15)
            raise ProviderError("summary unavailable")
        return AIMessage(content="The activity is called Cedar.")

    summary_model = SimpleNamespace(ainvoke=AsyncMock(side_effect=summarize))
    monkeypatch.setattr(memory, "build_model", lambda *_: summary_model)
    captured = []

    async def provider(config, messages, client, credential, settings, evidence):
        captured.append([message.content for message in messages])
        if messages[-1].content == "Guide":
            evidence.guides[guide.id] = guide.version
            yield "Restricted guide content"
        elif messages[-1].content == "Interrupt":
            yield "Partial reply"
            raise ProviderError("Provider unavailable")
        else:
            yield ThinkingDelta("Do not persist thinking")
            yield "Saved reply"

    monkeypatch.setattr(streaming, "stream_text", provider)
    settings = get_settings()

    def headers(user):
        return {
            "Authorization": f"Bearer {create_access_token(user.id, settings, auth_version=0)}"
        }

    async def send(content, *, conversation_id, create=False, turn_id=None, user=owner):
        return await api_client.post(
            "/api/v1/assistant/chat/stream",
            headers=headers(user),
            json={
                "conversation_id": str(conversation_id),
                "turn_id": str(turn_id or uuid.uuid4()),
                "create": create,
                "content": content,
            },
        )

    base = "/api/v1/assistant/conversations"
    conversation_id, turn_id = uuid.uuid4(), uuid.uuid4()
    transcript = f"{base}/{conversation_id}/turns"
    try:
        caplog.set_level("INFO", logger="uvicorn.error")
        first = await send(
            "The activity is called Cedar.",
            conversation_id=conversation_id,
            create=True,
            turn_id=turn_id,
        )
        assert "event: done" in first.text
        duplicate = await send(
            "Duplicate", conversation_id=conversation_id, turn_id=turn_id
        )
        assert "vimo_request_conflict" in duplicate.text
        assert len(captured) == 1
        assert (await api_client.get(base, headers=headers(outsider))).json()["data"][
            "items"
        ] == []
        assert (
            await api_client.get(transcript, headers=headers(outsider))
        ).status_code == 404
        assert (
            await api_client.delete(
                f"{base}/{conversation_id}", headers=headers(outsider)
            )
        ).status_code == 404
        foreign = await send(
            "Inject", conversation_id=conversation_id, create=True, user=outsider
        )
        assert "Conversation not found" in foreign.text

        assert (
            "event: done" in (await send("Guide", conversation_id=conversation_id)).text
        )
        assert "The activity is called Cedar." in captured[-1]
        assert (
            "event: done"
            in (await send("Follow up", conversation_id=conversation_id)).text
        )
        assert "Restricted guide content" in captured[-1]
        granted = False
        hidden = (await api_client.get(transcript, headers=headers(owner))).json()[
            "data"
        ]["items"]
        assert [row["status"] for row in hidden] == [
            "complete",
            "restricted",
            "restricted",
        ]
        assert all(row["answer"] is None for row in hidden[1:])

        assert (
            "event: error"
            in (await send("Interrupt", conversation_id=conversation_id)).text
        )
        for prompt in ("Four", "Five", "Six", "Seven", "Eight"):
            assert (
                "event: done"
                in (await send(prompt, conversation_id=conversation_id)).text
            )
        assert "Restricted guide content" not in captured[3]
        assert "Partial reply" not in captured[-1]
        assert summary_model.ainvoke.await_count == 1
        completions = [
            record.args
            for record in caplog.records
            if record.msg.startswith("vimo_stream_finished provider=")
        ]
        no_compaction_ms, failed_compaction_ms, cooldown_ms = [
            completions[index][5] for index in (0, -2, -1)
        ]
        print(
            f"Synthetic first answer in ms: normal={no_compaction_ms}, "
            f"failed compaction={failed_compaction_ms}, cooldown={cooldown_ms}"
        )
        assert failed_compaction_ms >= 150
        async with factory() as db:
            conversation = await db.get(AssistantConversation, conversation_id)
            assert conversation.summary is None
            assert conversation.summarized_through == 0
            assert conversation.compaction_retry_after > datetime.now(UTC)
            conversation.compaction_retry_after = datetime.now(UTC) - timedelta(
                seconds=1
            )
            await db.commit()
        assert (
            "event: done" in (await send("Nine", conversation_id=conversation_id)).text
        )
        assert (
            captured[-1][0]
            == "Conversation summary (background only):\nThe activity is called Cedar."
        )
        assert summary_model.ainvoke.await_count == 2
        assert "Restricted guide content" not in str(summary_model.ainvoke.call_args)
        async with factory() as db:
            conversation = await db.get(AssistantConversation, conversation_id)
            assert conversation.summary == "The activity is called Cedar."
            assert conversation.summarized_through == 5
            assert conversation.compaction_retry_after is None

        latest = await api_client.get(
            transcript, headers=headers(owner), params={"limit": 7}
        )
        assert latest.headers["cache-control"] == "no-store"
        page = latest.json()["data"]
        assert len(page["items"]) == 7
        assert page["items"][0]["status"] == "interrupted"
        assert page["items"][0]["answer"] is None
        assert "Do not persist thinking" not in latest.text
        older = (
            await api_client.get(
                transcript,
                headers=headers(owner),
                params={"before": page["next_before"]},
            )
        ).json()["data"]
        assert older["items"][0]["prompt"] == "The activity is called Cedar."
        assert older["next_before"] is None
        new_chat = uuid.uuid4()
        assert (
            "event: done"
            in (
                await send("A separate chat", conversation_id=new_chat, create=True)
            ).text
        )
        assert captured[-1] == ["A separate chat"]
        first_page = (
            await api_client.get(base, headers=headers(owner), params={"limit": 1})
        ).json()["data"]
        second_page = (
            await api_client.get(
                base,
                headers=headers(owner),
                params={"limit": 1, "cursor": first_page["next_cursor"]},
            )
        ).json()["data"]
        assert first_page["items"][0]["id"] == str(new_chat)
        assert second_page["items"][0]["id"] == str(conversation_id)
        assert (
            await api_client.delete(f"{base}/{conversation_id}", headers=headers(owner))
        ).status_code == 204
        assert (
            await api_client.get(transcript, headers=headers(owner))
        ).status_code == 404
        async with factory() as db:
            assert (
                await db.get(AssistantConversationTurn, (conversation_id, turn_id))
                is None
            )
    finally:
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id.in_([owner.id, outsider.id])))
            await db.commit()


@pytest.mark.asyncio
async def test_conversation_lease_rejects_concurrent_turn_and_fences_stale_writer(
    integration_engine, accounts
):
    owner = accounts[0]
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    async with factory() as db:
        db.add(owner)
        await db.commit()
    conversation_id = uuid.uuid4()
    requests = [
        PersistentChatRequest(
            conversation_id=conversation_id,
            turn_id=uuid.uuid4(),
            content="Concurrent prompt",
            create=True,
        )
        for _ in range(2)
    ]

    async def start(data):
        async with factory() as db:
            return await conversations.begin_turn(db, owner.id, data)

    try:
        results = await asyncio.gather(
            *(start(data) for data in requests), return_exceptions=True
        )
        assert (
            sum(
                isinstance(result, HTTPException) and result.status_code == 409
                for result in results
            )
            == 1
        )
        active, waiting = (
            requests
            if isinstance(results[0], AssistantConversation)
            else requests[::-1]
        )
        async with factory() as db:
            with pytest.raises(HTTPException, match="Wait for Vimo"):
                await conversations.delete_conversation(db, owner.id, conversation_id)
            await db.rollback()
            row = await db.get(AssistantConversation, conversation_id)
            row.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
            await db.commit()
        waiting = waiting.model_copy(update={"create": False})
        await start(waiting)
        async with factory() as db:
            assert not await conversations.finish_turn(
                db, owner.id, active, answer="Stale"
            )
            await db.rollback()
            assert await conversations.finish_turn(
                db, owner.id, waiting, answer="Durable"
            )
        async with factory() as db:
            page = await conversations.read_turns(db, owner, conversation_id, 20, None)
            assert [(row.status, row.answer) for row in page.items] == [
                ("interrupted", None),
                ("complete", "Durable"),
            ]
            interrupted, completed = page.items
            assert interrupted.submitted_at is not None
            assert interrupted.answered_at is None
            assert completed.submitted_at is not None
            assert completed.answered_at is not None
            assert completed.submitted_at <= completed.answered_at
    finally:
        async with factory() as db:
            await db.execute(delete(User).where(User.id == owner.id))
            await db.commit()
