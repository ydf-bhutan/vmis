"""Per-turn agent state and the live authorization every tool call goes through."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

import httpx
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.services.capability_access import (
    Capability,
    require_capability,
)
from app.modules.assistant.services.evidence import MANAGED_EVENT_LIMIT, Evidence
from app.modules.assistant.services.knowledge_answer import (
    NOT_FOUND,
    Passage,
    checked_reply,
)
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user
from app.modules.reports.schemas.assistant import ReportContext
from app.modules.users.models import User

MAX_TOOL_CALLS = 10
MAX_GUIDE_LINKS = 2


class ToolError(Exception):
    """A user-safe message returned to the model instead of tool data."""


@dataclass(frozen=True)
class TurnRef:
    """The saved turn that confirmed actions are attached to."""

    conversation_id: uuid.UUID
    turn_id: uuid.UUID


@dataclass(frozen=True)
class PageContext:
    """A validated description of the page the user opened Vimo from."""

    kind: str
    record_id: uuid.UUID | None = None


@dataclass
class AgentContext:
    """Everything a turn's tools need; built by the server, never by the model."""

    config: ProviderConfig
    http: httpx.AsyncClient
    credentials: HTTPAuthorizationCredentials
    settings: Settings
    user_id: uuid.UUID
    permissions: frozenset[str]
    capabilities: frozenset[Capability]
    evidence: Evidence = field(default_factory=Evidence)
    report_context: ReportContext | None = None
    turn: TurnRef | None = None
    page: PageContext | None = None
    # The user's latest message, for checking what was found against it.
    question: str = ""
    # Everything the tools returned in this reply, for checking its figures.
    returned: list[str] = field(default_factory=list)
    tool_calls: int = 0
    knowledge_misses: int = 0
    # Pages of the guides used in this reply, by address.
    guide_links: dict[str, str] = field(default_factory=dict)
    turn_events: set[uuid.UUID] = field(default_factory=set)

    def can(self, capability: Capability) -> bool:
        return capability in self.capabilities

    def count_tool_call(self) -> None:
        self.tool_calls += 1
        if self.tool_calls > MAX_TOOL_CALLS:
            raise ToolError(
                "The lookup limit for this reply was reached. Answer with the "
                "information already returned."
            )

    def record_knowledge(self, passages: list[Passage], guides: dict[str, str]) -> None:
        self.evidence.passages.extend(passages)
        self.guide_links.update(guides)
        if not passages and not guides:
            self.knowledge_misses += 1
            self.evidence.knowledge_missed = True

    def checked_knowledge_reply(self, reply: str) -> str:
        """Apply the rules a reply about documents must meet, whatever the model wrote."""
        if self.evidence.passages:
            reply = checked_reply(
                reply, self.evidence.passages, [*self.returned, self.question]
            )
            return reply + self.missing_guide_links(reply)
        # Another lookup may have answered; only a reply with nothing behind it is
        # replaced.
        return NOT_FOUND if self.knowledge_misses == self.tool_calls else reply

    def missing_guide_links(self, reply: str) -> str:
        """Links to the pages a guide describes, when the reply names none of them."""
        if any(f"]({url})" in reply for url in self.guide_links):
            return ""
        return "".join(
            f"\n\n[{title}]({url})"
            for url, title in list(self.guide_links.items())[:MAX_GUIDE_LINKS]
        )

    def record_managed_events(self, event_ids: set[uuid.UUID]) -> None:
        """Record events this reply depends on, bounded so replay checks stay cheap."""
        combined = self.turn_events | event_ids
        if len(combined) > MANAGED_EVENT_LIMIT:
            raise ToolError(
                "This reply already covers the maximum number of events. Summarize "
                "what you have and ask the user to narrow the request."
            )
        self.turn_events = combined
        self.evidence.managed_events |= event_ids


@dataclass(frozen=True)
class LiveActor:
    db: AsyncSession
    user: User
    permissions: frozenset[str]
    # Captured eagerly: a rollback expires ``user``, and reloading it lazily would
    # need IO outside the async session.
    user_id: uuid.UUID


@asynccontextmanager
async def live_actor(
    context: AgentContext, capability: Capability
) -> AsyncIterator[LiveActor]:
    """Reauthenticate and reload grants: a turn can outlive a permission change."""
    async with get_session_factory()() as db:
        user = await get_current_user(context.credentials, db, context.settings)
        if user.id != context.user_id:
            raise HTTPException(401, "Your session changed. Sign in again.")
        permissions = frozenset(await get_user_permission_codes(db, user.id))
        await require_capability(db, capability, permissions)
        yield LiveActor(db, user, permissions, user.id)


def require_permissions(actor: LiveActor, *codes: str, any_of: bool = False) -> None:
    granted = (
        any(code in actor.permissions for code in codes)
        if any_of
        else all(code in actor.permissions for code in codes)
    )
    if not granted:
        raise HTTPException(403, "This information is unavailable for your account.")
