"""Builders for Vimo agent tests: a turn context and fake live authorization."""

import uuid
from collections.abc import Callable, Collection
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import get_settings
from app.modules.assistant.agent import context as agent_context
from app.modules.assistant.agent.context import AgentContext, TurnRef
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.services.capability_access import Capability


class FakeSession:
    """An async session stand-in for tools whose repositories are patched."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass

    async def commit(self):
        pass

    async def rollback(self):
        pass


def make_context(
    *,
    permissions: Collection[str] = (),
    capabilities: Collection[Capability] = tuple(Capability),
    user_id: uuid.UUID | None = None,
    turn: bool = False,
    http: httpx.AsyncClient | None = None,
) -> AgentContext:
    return AgentContext(
        config=ProviderConfig(
            provider="openai", model="test-model", url="https://example.test", key=None
        ),
        http=http or SimpleNamespace(),  # type: ignore[arg-type]
        credentials=HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="synthetic"
        ),
        settings=get_settings(),
        user_id=user_id or uuid.uuid4(),
        permissions=frozenset(permissions),
        capabilities=frozenset(capabilities),
        turn=TurnRef(uuid.uuid4(), uuid.uuid4()) if turn else None,
    )


def fake_live_actor(
    monkeypatch,
    context: AgentContext,
    permissions: Collection[str] | Callable[[int], Collection[str]] = (),
    *,
    session: object | None = None,
) -> AsyncMock:
    """Make ``live_actor`` succeed for ``context``'s user without a database.

    ``permissions`` may be a function of the authentication count, to model a
    grant that changes while a tool runs. Returns the authentication mock.
    """
    user = SimpleNamespace(id=context.user_id)
    authenticate = AsyncMock(return_value=user)

    async def permission_codes(*_args):
        if callable(permissions):
            return set(permissions(authenticate.await_count))
        return set(permissions)

    monkeypatch.setattr(
        agent_context, "get_session_factory", lambda: lambda: session or FakeSession()
    )
    monkeypatch.setattr(agent_context, "get_current_user", authenticate)
    monkeypatch.setattr(agent_context, "get_user_permission_codes", permission_codes)
    monkeypatch.setattr(agent_context, "require_capability", AsyncMock())
    return authenticate
