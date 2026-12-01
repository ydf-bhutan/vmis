"""Apply Vimo rollout settings in addition to the caller's existing permissions."""

from collections.abc import Collection
from enum import StrEnum

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.models import AssistantSettings


class Capability(StrEnum):
    GUIDANCE = "guidance"
    SHORTLISTING = "shortlisting"
    REPORTING = "reporting"

    @property
    def permission(self) -> str:
        return f"assistant.{self.value}.use"


async def capability_available(
    db: AsyncSession, capability: Capability, permissions: Collection[str]
) -> bool:
    return capability in await available_capabilities(db, {capability}, permissions)


async def available_capabilities(
    db: AsyncSession, requested: Collection[Capability], permissions: Collection[str]
) -> frozenset[Capability]:
    granted = {
        capability for capability in requested if capability.permission in permissions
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
