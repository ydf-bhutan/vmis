import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.modules.assistant import router
from app.modules.assistant.guidance import search
from app.modules.assistant.models import (
    AssistantConversation,
    AssistantConversationTurn,
)
from app.modules.assistant.providers import ProviderConfig, ProviderError, ThinkingDelta
from app.modules.assistant.schemas import PersistentChatRequest
from app.modules.assistant.services import conversations, memory, streaming
from app.modules.auth.services.security import create_access_token
from app.modules.users.models import User
from tests.support.factories import make_user


@pytest.fixture
def accounts():
    return [
        make_user(username=f"vimo-{key}", email=f"vimo-{key}@example.test")
        for key in (uuid.uuid4().hex[:10], uuid.uuid4().hex[:10])
    ]


@pytest.mark.asyncio
async def test_saved_stream_reopens_compacts_and_revokes_evidence(
    api_client, integration_engine, accounts, monkeypatch
):
    owner, outsider = accounts
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    async with factory() as db:
        db.add_all(accounts)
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

    async def permission(*_):
        return granted

    monkeypatch.setattr(conversations, "has_permission", permission)
    summary_model = SimpleNamespace(
        ainvoke=AsyncMock(
            side_effect=[
                ProviderError("summary unavailable"),
                AIMessage(content="The activity is called Cedar."),
            ]
        )
    )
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
        assert "already received" in duplicate.text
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
        assert (
            captured[-1][0]
            == "Conversation summary (background only):\nThe activity is called Cedar."
        )
        assert summary_model.ainvoke.await_count == 2
        assert "Restricted guide content" not in str(summary_model.ainvoke.call_args)
        async with factory() as db:
            conversation = await db.get(AssistantConversation, conversation_id)
            assert conversation.summary == "The activity is called Cedar."
            assert conversation.summarized_through == 4

        latest = await api_client.get(
            transcript, headers=headers(owner), params={"limit": 6}
        )
        assert latest.headers["cache-control"] == "no-store"
        page = latest.json()["data"]
        assert len(page["items"]) == 6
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
    finally:
        async with factory() as db:
            await db.execute(delete(User).where(User.id == owner.id))
            await db.commit()
