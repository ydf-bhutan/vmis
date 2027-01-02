"""Administrator configuration of the Vimo provider, limits and capabilities."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.assistant.schemas.assistant import (
    AssistantSettingsRead,
    AssistantSettingsUpdate,
)
from app.modules.assistant.services import settings as settings_service
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["Vimo assistant"])


@router.get(
    "/admin/assistant-settings", response_model=ApiResponse[AssistantSettingsRead]
)
async def read_settings(
    actor: WorkflowActor = Depends(require_actor_permission("assistant.settings.read")),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return await settings_service.read_settings(db, settings, actor)


@router.put(
    "/admin/assistant-settings", response_model=ApiResponse[AssistantSettingsRead]
)
async def update_settings(
    data: AssistantSettingsUpdate,
    actor: WorkflowActor = Depends(
        require_actor_permission("assistant.settings.update")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return await settings_service.update_settings(data, actor, db, settings)
