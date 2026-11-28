import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import get_settings
from app.modules.assistant.agent import tools
from app.modules.assistant.agent.events import NameProposalEvent
from app.modules.assistant.agent.runner import stream_agent
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas import ChatMessage


@pytest.mark.asyncio
async def test_agent_calls_lookup_and_streams_response(monkeypatch):
    target = uuid.uuid4()
    calls = []

    async def handle(request):
        payload = json.loads(request.content)
        calls.append(payload)
        if len(calls) == 1:
            items = [
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {
                                "role": "assistant",
                                "tool_calls": [
                                    {
                                        "index": 0,
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "find_users",
                                            "arguments": '{"query":"Tashi"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": None,
                        }
                    ]
                },
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            ]
        else:
            items = [
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": "Found Tashi."},
                            "finish_reason": None,
                        }
                    ]
                },
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
        return httpx.Response(
            200,
            content="".join("data: " + json.dumps(item) + "\n\n" for item in items)
            + "data: [DONE]\n\n",
            headers={"content-type": "text/event-stream"},
        )

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

    monkeypatch.setattr(tools, "get_session_factory", lambda: lambda: Session())
    monkeypatch.setattr(
        tools.user_tools,
        "actor_with_permissions",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        tools.user_tools,
        "search_users",
        AsyncMock(
            return_value={
                "users": [{"id": str(target), "username": "tashi", "name": "Tashi"}],
                "has_more": False,
            }
        ),
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        events = [
            item
            async for item in stream_agent(
                ProviderConfig(
                    "compatible",
                    "test-model",
                    "https://provider.example/v1",
                    "synthetic",
                ),
                [ChatMessage(role="user", content="Find Tashi")],
                client,
                HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic"),
                get_settings(),
            )
        ]
    assert "Found Tashi." in events
    assert any(message.get("role") == "tool" for message in calls[1]["messages"])
    assert all(not isinstance(event, NameProposalEvent) for event in events)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "optional_names",
    [
        {},
        {"middle_name": None, "last_name": None},
        {"middle_name": "None", "last_name": "None"},
    ],
)
async def test_name_tool_emits_server_proposal_without_writing_user(
    monkeypatch, optional_names
):
    target = uuid.uuid4()
    proposal = {
        "proposal_id": str(uuid.uuid4()),
        "username": "tashi",
        "current_name": "Tashi",
        "proposed_name": "Tashi",
        "expires_at": "2026-11-05T12:00:00Z",
    }
    count = 0

    async def handle(request):
        nonlocal count
        count += 1
        if count == 1:
            items = [
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {
                                "role": "assistant",
                                "tool_calls": [
                                    {
                                        "index": 0,
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "prepare_user_name_change",
                                            "arguments": json.dumps(
                                                {
                                                    "user_id": str(target),
                                                    "first_name": "Tashi",
                                                    **optional_names,
                                                }
                                            ),
                                        },
                                    }
                                ],
                            },
                            "finish_reason": None,
                        }
                    ]
                },
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            ]
        else:
            items = [
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": "Please confirm."},
                            "finish_reason": None,
                        }
                    ]
                },
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
        return httpx.Response(
            200,
            content="".join("data: " + json.dumps(item) + "\n\n" for item in items)
            + "data: [DONE]\n\n",
            headers={"content-type": "text/event-stream"},
        )

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

    monkeypatch.setattr(tools, "get_session_factory", lambda: lambda: Session())
    monkeypatch.setattr(
        tools.user_tools,
        "actor_with_permissions",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    prepare = AsyncMock(return_value=proposal)
    monkeypatch.setattr(tools.user_tools, "propose_name", prepare)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        events = [
            item
            async for item in stream_agent(
                ProviderConfig(
                    "compatible",
                    "test-model",
                    "https://provider.example/v1",
                    "synthetic",
                ),
                [ChatMessage(role="user", content="Rename Tashi")],
                client,
                HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic"),
                get_settings(),
            )
        ]
    assert [
        item.proposal for item in events if isinstance(item, NameProposalEvent)
    ] == [proposal]
    assert "Please confirm." in events
    prepare.assert_awaited_once()
    name = prepare.await_args.args[3]
    assert name.first_name == "Tashi"
    assert name.middle_name is None
    assert name.last_name is None
