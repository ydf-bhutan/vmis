"""Apply Vimo rollout settings in addition to the caller's existing permissions."""

from collections.abc import Collection
from enum import StrEnum

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.models import AssistantSettings


class Capability(StrEnum):
    """A group of Vimo tools that administrators can pause and grant per role.

    Each capability is an extra gate: tools still require the underlying domain
    permission and run the domain's own scope and state checks.
    """

    GUIDANCE = "guidance"
    PERSONAL = "personal"
    COORDINATION = "coordination"
    REPORTING = "reporting"
    ACTIONS = "actions"

    @property
    def permission(self) -> str:
        return f"assistant.{self.value}.use"


def may_use_vimo(permissions: Collection[str]) -> bool:
    """Whether any Vimo permission is granted, even if its tools are paused."""
    return any(capability.permission in permissions for capability in Capability)


async def capability_available(
    db: AsyncSession, capability: Capability, permissions: Collection[str]
) -> bool:
    return capability in await available_capabilities(db, {capability}, permissions)


async def available_capabilities(
    db: AsyncSession,
    requested: Collection[Capability] | None,
    permissions: Collection[str],
) -> frozenset[Capability]:
    """Return the requested capabilities (all when None) this account may use now."""
    granted = {
        capability
        for capability in (Capability if requested is None else requested)
        if capability.permission in permissions
    }
    if not granted:
        return frozenset()
    row = await db.get(AssistantSettings, 1, populate_existing=True)
    if not row or not row.enabled:
        return frozenset()
    return frozenset(granted.difference(row.disabled_capabilities))


async def require_capability(
    db: AsyncSession, capability: Capability, permissions: Collection[str]
) -> None:
    if not await capability_available(db, capability, permissions):
        raise HTTPException(
            403, "This Vimo capability is unavailable for your account."
        )
