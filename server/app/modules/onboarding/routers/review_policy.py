from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.onboarding.schemas.review_policy import (
    ReviewPolicyRead,
    ReviewPolicyUpdate,
)
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import read_policy, update_policy
from app.shared import ApiResponse

router = APIRouter(
    prefix="/api/v1/admin/onboarding-settings", tags=["Onboarding settings"]
)


@router.get("", response_model=ApiResponse[ReviewPolicyRead])
async def read(
    actor: WorkflowActor = Depends(
        require_actor_permission("onboarding.settings.read")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {"data": await read_policy(db, settings)}


@router.put("", response_model=ApiResponse[ReviewPolicyRead])
async def update(
    data: ReviewPolicyUpdate,
    actor: WorkflowActor = Depends(
        require_actor_permission("onboarding.settings.update")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {"data": await update_policy(db, actor, settings, data)}
