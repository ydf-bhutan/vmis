from sqlalchemy import select
from sqlalchemy.engine import ScalarResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import CoordinatorApplication
from app.modules.onboarding.services.common import WorkflowActor


async def recent_applications(
    actor: WorkflowActor,
    db: AsyncSession,
) -> ScalarResult[CoordinatorApplication]:
    applications = await db.scalars(
        select(CoordinatorApplication)
        .where(CoordinatorApplication.applicant_user_id == actor.user_id)
        .order_by(CoordinatorApplication.submitted_at.desc(), CoordinatorApplication.id)
        .limit(20)
    )
    return applications
