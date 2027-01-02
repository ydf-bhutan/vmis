import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization
from app.modules.volunteer_shortlists.schemas.shortlist import ShortlistKind


async def require_organization_filter(
    kind: ShortlistKind,
    organization_id: uuid.UUID | None,
    actor: WorkflowActor,
    db: AsyncSession,
) -> None:
    if organization_id is not None:
        if kind != "volunteer":
            raise HTTPException(
                422, "Organization filter applies to volunteer shortlists"
            )
        if "volunteers.read_all" not in actor.permissions and (
            await db.scalar(
                select(Organization.id).where(
                    Organization.id == organization_id,
                    managed_organization_scope(actor.user_id),
                )
            )
            is None
        ):
            raise HTTPException(404, "Organization / Institution not found")
