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
from app.modules.assistant.actions import service as action_service
from app.modules.assistant.agent import context as agent_context
from app.modules.assistant.guidance.catalog import GUIDES
from app.modules.assistant.models import (
    AssistantConversation,
    AssistantConversationTurn,
    AssistantSettings,
)
from app.modules.assistant.providers import ProviderConfig, ProviderError, ThinkingDelta
from app.modules.assistant.routers import chat as router
from app.modules.assistant.schemas.assistant import PersistentChatRequest
from app.modules.assistant.services import conversations, memory, streaming
from app.modules.assistant.tools import reporting as reporting_tool
from app.modules.auth.services.security import create_access_token
from app.modules.notifications.models.message import NotificationMessage
from app.modules.notifications.models.receipt import NotificationReceipt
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
    for module in (router, streaming, agent_context, reporting_tool, action_service):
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
async def test_proposed_action_runs_only_after_owner_confirmation(
    api_client, integration_engine, accounts, monkeypatch
):
    owner, outsider = accounts
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    message_key = f"vimo-action-{uuid.uuid4().hex}"
    async with factory() as db:
        db.add_all(accounts)
        db.add(
            AssistantSettings(id=1, provider="ollama", model="fixture", enabled=True)
        )
        await db.flush()
        db.add(
            NotificationReceipt(
                user_id=owner.id,
                message=NotificationMessage(
                    idempotency_key=message_key,
                    fingerprint="0" * 64,
                    type="VIMO_TEST",
                    category="SYSTEM",
                    title="Synthetic reminder",
                    body="Review your profile.",
                    channels=["IN_APP"],
                ),
            )
        )
        await db.commit()

    async def request_db():
        async with factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
    for module in (router, streaming, agent_context, action_service):
        monkeypatch.setattr(module, "get_session_factory", lambda: factory)
    config = ProviderConfig(
        "compatible", "fixture", "https://provider.example/v1", "synthetic"
    )
    monkeypatch.setattr(router, "active_provider", AsyncMock(return_value=(config, 1)))
    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    granted = {"assistant.actions.use"}
    permissions = AsyncMock(side_effect=lambda *_: set(granted))
    for module in (streaming, agent_context, action_service, conversations):
        monkeypatch.setattr(module, "get_user_permission_codes", permissions)
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append(body)
        if not any(message["role"] == "tool" for message in body["messages"]):
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "mark_read",
                        "type": "function",
                        "function": {
                            "name": "request_mark_notifications_read",
                            "arguments": "{}",
                        },
                    }
                ],
            }
            finish = "tool_calls"
        else:
            delta = {"content": "Confirm the card to mark it as read."}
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

    settings = get_settings()

    def headers(user):
        return {
            "Authorization": f"Bearer {create_access_token(user.id, settings, auth_version=0)}"
        }

    conversation_id = uuid.uuid4()

    async def send(content, *, create=False):
        return await api_client.post(
            "/api/v1/assistant/chat/stream",
            headers=headers(owner),
            json={
                "conversation_id": str(conversation_id),
                "turn_id": str(uuid.uuid4()),
                "create": create,
                "content": content,
                "page_path": "/dashboard/notifications",
            },
        )

    async def read_at():
        async with factory() as db:
            return await db.scalar(
                select(NotificationReceipt.read_at).where(
                    NotificationReceipt.user_id == owner.id
                )
            )

    try:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handle)
        ) as provider_http:
            with monkeypatch.context() as provider_patch:
                provider_patch.setattr(
                    app.state.assistant_runtime, "http", provider_http
                )
                first = await send("Mark my notifications as read", create=True)
                assert "event: done" in first.text, first.text
                assert "event: action" in first.text, (
                    [t["function"]["name"] for t in calls[0].get("tools", [])],
                    calls[-1]["messages"][-1],
                )
                frame = next(
                    block
                    for block in first.text.split("\n\n")
                    if block.startswith("event: action")
                )
                proposal = json.loads(frame.split("data: ", 1)[1])
                assert proposal["status"] == "pending"
                assert proposal["confirm_label"] == "Mark as read"
                assert "notifications" in calls[0]["messages"][0]["content"]
                # Proposing changed nothing.
                assert await read_at() is None

                transcript = f"/api/v1/assistant/conversations/{conversation_id}/turns"
                saved = (
                    await api_client.get(transcript, headers=headers(owner))
                ).json()
                assert saved["data"]["items"][0]["actions"][0]["id"] == proposal["id"]

                base = f"/api/v1/assistant/actions/{proposal['id']}"
                foreign = await api_client.post(
                    f"{base}/confirm", headers=headers(outsider)
                )
                assert foreign.status_code == 404
                granted.clear()
                revoked = await api_client.post(
                    f"{base}/confirm", headers=headers(owner)
                )
                assert revoked.status_code == 403
                assert await read_at() is None
                granted.add("assistant.actions.use")

                confirmed = await api_client.post(
                    f"{base}/confirm", headers=headers(owner)
                )
                assert confirmed.status_code == 200
                result = confirmed.json()["data"]
                assert result["status"] == "completed"
                assert result["result"]["message"] == "Marked 1 notification as read."
                assert await read_at() is not None
                replay = await api_client.post(
                    f"{base}/confirm", headers=headers(owner)
                )
                assert replay.json()["data"] == result
                late_cancel = await api_client.post(
                    f"{base}/cancel", headers=headers(owner)
                )
                assert late_cancel.json()["data"]["status"] == "completed"

                # With nothing unread the tool declines, so no card is shown.
                second = await send("Mark them as read again")
                assert "event: done" in second.text
                assert "event: action" not in second.text
    finally:
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(
                delete(NotificationMessage).where(
                    NotificationMessage.idempotency_key == message_key
                )
            )
            await db.execute(delete(User).where(User.id.in_([owner.id, outsider.id])))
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
    other_capability = False
    guide = next(guide for guide in GUIDES if guide.permissions)

    async def permissions(*_):
        if granted:
            return {*guide.permissions, "assistant.guidance.use"}
        return {"assistant.personal.use"} if other_capability else set()

    monkeypatch.setattr(conversations, "get_user_permission_codes", permissions)

    async def summarize(*_):
        if summary_model.ainvoke.await_count == 1:
            await asyncio.sleep(0.15)
            raise ProviderError("summary unavailable")
        return AIMessage(content="The activity is called Cedar.")

    summary_model = SimpleNamespace(ainvoke=AsyncMock(side_effect=summarize))
    # Small limits: a chat this long is summarized before the next reply.
    monkeypatch.setattr(memory, "BEFORE_REPLY", memory.Room(size=24_000, turns=6))
    monkeypatch.setattr(memory, "KEEP", memory.Room(size=6_000, turns=4))
    monkeypatch.setattr(memory, "build_model", lambda *_: summary_model)
    monkeypatch.setattr(router, "get_user_permission_codes", permissions)
    captured = []

    async def provider(config, messages, client, context):
        captured.append([message.content for message in messages])
        if messages[-1].content == "Guide":
            context.evidence.guides[guide.id] = guide.version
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
        refused = await send("Anything", conversation_id=conversation_id)
        assert refused.status_code == 403
        assert len(captured) == 3

        # Another Vimo permission keeps the chat open without the guide.
        other_capability = True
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
        assert captured[-1][0] == memory.SUMMARY_LABEL + "The activity is called Cedar."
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
        # The line goes above the reply that had to wait for the summary.
        changes = {item["prompt"]: item["context_change"] for item in page["items"]}
        assert changes["Eight"] == "compacted"
        assert changes["Nine"] is None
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


@pytest.mark.asyncio
async def test_context_commands_are_owner_only_and_keep_the_transcript(
    api_client, integration_engine, accounts, monkeypatch
):
    owner, outsider = accounts
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    conversation_id = uuid.uuid4()
    now = datetime.now(UTC)
    async with factory() as db:
        db.add_all(accounts)
        await db.flush()
        db.add(
            AssistantConversation(
                id=conversation_id,
                owner_id=owner.id,
                title="Chat",
                updated_at=now,
                last_turn=5,
                summary="Old",
                summarized_through=1,
            )
        )
        await db.flush()
        db.add_all(
            AssistantConversationTurn(
                conversation_id=conversation_id,
                id=uuid.uuid4(),
                position=position,
                prompt=f"Question {position}",
                answer="Answer",
            )
            for position in range(1, 6)
        )
        await db.commit()

    async def request_db():
        async with factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)

    def headers(user):
        token = create_access_token(user.id, get_settings(), auth_version=0)
        return {"Authorization": f"Bearer {token}"}

    base = f"/api/v1/assistant/conversations/{conversation_id}"
    try:
        async with factory() as db:
            # A row read earlier in the session must not hide another window's reply.
            stale = await conversations.owned_conversation(
                db, owner.id, conversation_id
            )
            await db.commit()
            async with factory() as other:
                row = await other.get(AssistantConversation, conversation_id)
                row.active_turn_id = uuid.uuid4()
                row.lease_expires_at = datetime.now(UTC) + timedelta(minutes=1)
                await other.commit()
            assert stale.active_turn_id is None
            with pytest.raises(HTTPException) as replying:
                await conversations.claim_context(db, owner.id, conversation_id)
            assert replying.value.status_code == 409
            await db.rollback()
            async with factory() as other:
                row = await other.get(AssistantConversation, conversation_id)
                row.active_turn_id = row.lease_expires_at = None
                await other.commit()
            chat, claim = await conversations.claim_context(
                db, owner.id, conversation_id
            )
            batch = await memory.load_requested_batch(db, chat)
            assert [turn.position for turn in batch] == [2, 3]
        busy = await api_client.post(f"{base}/clear-context", headers=headers(owner))
        assert busy.status_code == 409
        async with factory() as db:
            assert await conversations.save_compaction(
                db,
                owner.id,
                conversation_id,
                claim,
                conversations.Compaction("New", 3),
            )
            assert not await conversations.save_compaction(
                db,
                owner.id,
                conversation_id,
                uuid.uuid4(),
                conversations.Compaction("Lost claim", 4),
            )
            await conversations.release_context(db, owner.id, conversation_id, claim)
            chat = await db.get(AssistantConversation, conversation_id)
            assert (chat.summary, chat.summarized_through) == ("New", 3)
            assert chat.active_turn_id is None

        denied = await api_client.post(
            f"{base}/clear-context", headers=headers(outsider)
        )
        assert denied.status_code == 404
        cleared = await api_client.post(f"{base}/clear-context", headers=headers(owner))
        assert cleared.status_code == 204
        async with factory() as db:
            chat = await db.get(AssistantConversation, conversation_id)
            assert (chat.summary, chat.summarized_through) == (None, 5)
        turns = await api_client.get(f"{base}/turns", headers=headers(owner))
        items = turns.json()["data"]["items"]
        assert len(items) == 5
        # Kept with the chat, so the line is still there after a reload.
        assert [item["context_change"] for item in items] == [None] * 4 + ["cleared"]
    finally:
        async with factory() as db:
            await db.execute(delete(User).where(User.id.in_([owner.id, outsider.id])))
            await db.commit()


@pytest.mark.asyncio
async def test_long_chat_is_summarized_beside_it_after_a_reply(
    api_client, integration_engine, accounts, monkeypatch
):
    owner, _ = accounts
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    async with factory() as db:
        db.add(owner)
        db.add(
            AssistantSettings(id=1, provider="ollama", model="fixture", enabled=True)
        )
        await db.commit()

    async def request_db():
        async with factory() as db:
            yield db

    async def permissions(*_):
        return {"assistant.personal.use"}

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
    config = ProviderConfig("ollama", "fixture", "http://127.0.0.1", None)
    for module in (router, streaming):
        monkeypatch.setattr(module, "get_session_factory", lambda: factory)
    monkeypatch.setattr(router, "active_provider", AsyncMock(return_value=(config, 1)))
    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    for module in (router, conversations):
        monkeypatch.setattr(module, "get_user_permission_codes", permissions)
    monkeypatch.setattr(memory, "AFTER_REPLY", memory.Room(size=16_000, turns=3))
    monkeypatch.setattr(memory, "KEEP", memory.Room(size=6_000, turns=2))

    release = asyncio.Event()
    answers: list[object] = []
    calls: list[list[int]] = []

    async def compact(_config, _client, _summary, batch, **_):
        calls.append([turn.position for turn in batch])
        await release.wait()
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(memory, "compact", compact)
    captured = []

    async def provider(_config, messages, _client, _context):
        captured.append([message.content for message in messages])
        yield "Reply"

    monkeypatch.setattr(streaming, "stream_text", provider)
    token = create_access_token(owner.id, get_settings(), auth_version=0)
    headers = {"Authorization": f"Bearer {token}"}
    conversation_id = uuid.uuid4()
    base = f"/api/v1/assistant/conversations/{conversation_id}"

    async def send(content):
        response = await api_client.post(
            "/api/v1/assistant/chat/stream",
            headers=headers,
            json={
                "conversation_id": str(conversation_id),
                "turn_id": str(uuid.uuid4()),
                "create": True,
                "content": content,
            },
        )
        assert "event: done" in response.text

    async def changes():
        page = (await api_client.get(f"{base}/turns", headers=headers)).json()["data"]
        return {
            item["prompt"]: item["context_change"]
            for item in page["items"]
            if item["context_change"]
        }

    async def background_done():
        async with asyncio.timeout(5):
            while app.state.assistant_runtime._background:
                await asyncio.sleep(0.01)

    async def chat():
        async with factory() as db:
            return await db.get(AssistantConversation, conversation_id)

    try:
        for prompt in ("One", "Two", "Three"):
            await send(prompt)
        assert calls == [] and await changes() == {}

        # The reply is finished while the summary is still being made.
        await send("Four")
        assert await changes() == {"Four": "compacting"}
        await send("Five")
        assert captured[-1][0] == "One"
        assert calls == [[1, 2]]
        assert await changes() == {"Four": "compacting"}
        answers.append(conversations.Compaction("Summary", 2))
        release.set()
        await background_done()
        assert await changes() == {"Four": "compacted"}
        saved = await chat()
        assert (saved.summary, saved.summarized_through) == ("Summary", 2)

        # A failed summary leaves no line, and the chat waits before trying again.
        answers.append(HTTPException(429, "Budget reached"))
        await send("Six")
        assert captured[-1][0].endswith("Summary")
        assert captured[-1][1] == "Three"
        await background_done()
        assert calls[-1] == [3, 4]
        assert await changes() == {"Four": "compacted"}
        await send("Seven")
        assert len(calls) == 2
        async with factory() as db:
            row = await db.get(AssistantConversation, conversation_id)
            assert row.compaction_retry_after > datetime.now(UTC)
            row.compaction_retry_after = None
            await db.commit()

        # Clearing while a summary is made wins over that summary.
        release.clear()
        await send("Eight")
        assert await changes() == {"Four": "compacted", "Eight": "compacting"}
        cleared = await api_client.post(f"{base}/clear-context", headers=headers)
        assert cleared.status_code == 204
        answers.append(conversations.Compaction("Too late", 6))
        release.set()
        await background_done()
        saved = await chat()
        assert (saved.summary, saved.summarized_through) == (None, 8)
        assert await changes() == {"Four": "compacted", "Eight": "cleared"}

        # A worker that stopped halfway does not leave the chat summarizing.
        async with factory() as db:
            turn = await db.scalar(
                select(AssistantConversationTurn).where(
                    AssistantConversationTurn.conversation_id == conversation_id,
                    AssistantConversationTurn.position == 7,
                )
            )
            turn.context_change = "compacting"
            turn.answered_at -= conversations.COMPACTING_DURATION
            await db.commit()
            assert not await conversations.is_compacting(db, conversation_id)
        assert "Seven" not in await changes()
    finally:
        release.set()
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id == owner.id))
            await db.commit()
