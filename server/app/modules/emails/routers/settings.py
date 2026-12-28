from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.emails.models import EmailJob, EmailSenderPause, EmailSettings
from app.modules.emails.schemas.settings import (
    EmailQuotaRead,
    EmailSettingsRead,
    EmailSettingsUpdate,
    EmailSettingsVersion,
)
from app.modules.emails.services.quota import oldest_ready_critical, sender_scope, usage
from app.modules.emails.services.settings import read_settings, resolve, save_settings
from app.modules.onboarding.services.common import (
    WorkflowActor,
    now,
    require_actor_permission,
)
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/admin/email-settings", tags=["Email settings"])
manager = Depends(require_actor_permission("email_delivery.manage"))


@router.get("", response_model=ApiResponse[EmailSettingsRead])
async def settings_read(
    response: Response,
    _actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
    base: Settings = Depends(get_settings),
):
    response.headers["Cache-Control"] = "no-store"
    return {"data": read_settings(base, await db.get(EmailSettings, 1))}


@router.put("", response_model=ApiResponse[EmailSettingsRead])
async def settings_update(
    data: EmailSettingsUpdate,
    response: Response,
    actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
    base: Settings = Depends(get_settings),
):
    response.headers["Cache-Control"] = "no-store"
    return {"data": await save_settings(db, base, actor, data.version, data)}


@router.post("/reset", response_model=ApiResponse[EmailSettingsRead])
async def reset(
    data: EmailSettingsVersion,
    response: Response,
    actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
    base: Settings = Depends(get_settings),
):
    response.headers["Cache-Control"] = "no-store"
    return {"data": await save_settings(db, base, actor, data.version, None)}


@router.get("/quota", response_model=ApiResponse[EmailQuotaRead])
async def quota(
    response: Response,
    _actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
    base: Settings = Depends(get_settings),
):
    response.headers["Cache-Control"] = "no-store"
    effective, _ = resolve(base, await db.get(EmailSettings, 1))
    current = now()
    scope = sender_scope(effective)
    pause = await db.get(EmailSenderPause, scope)
    counts = {
        status: count
        for status, count in await db.execute(
            select(EmailJob.status, func.count()).group_by(EmailJob.status)
        )
    }
    oldest = await oldest_ready_critical(db, current)
    accepted = await db.scalar(
        select(func.max(EmailJob.sent_at)).where(EmailJob.status == "SENT")
    )
    return {
        "data": {
            "enabled": effective.email_enabled,
            "windows": await usage(db, effective, current),
            "counts": counts,
            "oldest_ready_critical_at": oldest,
            "last_accepted_at": accepted,
            "pause": {"reason": pause.reason, "retry_at": pause.retry_at}
            if pause
            else None,
        }
    }
