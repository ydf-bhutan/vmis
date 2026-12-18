"""Owner decisions on changes Vimo proposed. Confirmation is the only way to run one."""

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.assistant.actions import service
from app.modules.assistant.actions.schemas import ActionRead
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/assistant/actions", tags=["Vimo assistant"])


@router.post("/{action_id}/confirm", response_model=ApiResponse[ActionRead])
async def confirm_action(
    action_id: uuid.UUID,
    response: Response,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(data=await service.confirm(db, actor, action_id, settings))


@router.post("/{action_id}/cancel", response_model=ApiResponse[ActionRead])
async def cancel_action(
    action_id: uuid.UUID,
    response: Response,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(data=await service.cancel(db, actor, action_id))
