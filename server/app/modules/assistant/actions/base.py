"""The contract every confirmed Vimo action implements.

An action has two phases. ``prepare`` runs during the chat turn: it validates
the model's arguments against current records without changing anything and
returns the preview the user will confirm. ``execute`` runs only from the
owner's confirmation request, after fresh authorization, and calls the owning
domain service, which keeps its own transactions, checks and audit trail.
"""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.services.capability_access import Capability


class ActionRejected(Exception):
    """The action cannot be offered now; the message is safe to show the user."""


@dataclass(frozen=True)
class ActionActor:
    user_id: uuid.UUID
    permissions: frozenset[str]


@dataclass(frozen=True)
class ActionPreview:
    title: str
    summary: str
    confirm_label: str
    details: list[tuple[str, str]] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "title": self.title,
            "summary": self.summary,
            "confirm_label": self.confirm_label,
            "details": [
                {"label": label, "value": value} for label, value in self.details
            ],
        }


@dataclass(frozen=True)
class ActionOutcome:
    message: str
    href: str | None = None
    link_label: str | None = None

    def as_dict(self) -> dict:
        return {
            "message": self.message,
            "href": self.href,
            "link_label": self.link_label,
        }


class ActionHandler[Arguments: BaseModel](ABC):
    kind: ClassVar[str]
    tool_name: ClassVar[str]
    description: ClassVar[str]
    arguments: type[Arguments]
    # Every listed permission is required, in addition to the actions capability.
    permissions: ClassVar[frozenset[str]] = frozenset()
    # Staff changes also need the capability that covers the records they touch.
    capability: ClassVar[Capability | None] = None
    # Personal inbox and bookmark changes stay out of the audit history.
    audited: ClassVar[bool] = True

    def allowed(self, permissions: frozenset[str]) -> bool:
        return self.permissions <= permissions

    @abstractmethod
    async def prepare(
        self, db: AsyncSession, actor: ActionActor, arguments: Arguments
    ) -> ActionPreview: ...

    @abstractmethod
    async def execute(
        self,
        db: AsyncSession,
        actor: ActionActor,
        arguments: Arguments,
        settings: Settings,
    ) -> ActionOutcome: ...
