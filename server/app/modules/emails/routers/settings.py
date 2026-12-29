import uuid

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
    TestEmailRead,
)
from app.modules.emails.services.labels import UNKNOWN_PROBLEM, problem
from app.modules.emails.services.quota import oldest_ready_critical, sender_scope, usage
from app.modules.emails.services.settings import read_settings, resolve, save_settings
from app.modules.emails.services.test_send import own_test_email, send_test_email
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


def test_result(job: EmailJob) -> TestEmailRead:
    return TestEmailRead.model_validate(
        {
            "id": job.id,
            "recipient_email": job.recipient_email,
            "status": job.status,
            "problem": problem(job.last_error_code),
        }
    )


@router.post(
    "/test",
    response_model=ApiResponse[TestEmailRead],
    status_code=202,
    summary="Send yourself a test email",
    description="Requires email_delivery.manage. Queues one message to the signed-in person's own address with the saved settings; no other recipient can be chosen. 409 when email is off, 429 within a minute of the last test.",
)
async def test_send(
    response: Response,
    actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
    base: Settings = Depends(get_settings),
):
    response.headers["Cache-Control"] = "no-store"
    return {"data": test_result(await send_test_email(db, base, actor))}


@router.get(
    "/test/{job_id}",
    response_model=ApiResponse[TestEmailRead],
    summary="Check your test email",
    description="Requires email_delivery.manage. Only the person who asked for the test can read it. SENT means the mail server accepted it.",
)
async def test_read(
    job_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return {"data": test_result(await own_test_email(db, actor, job_id))}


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
            "pause": {
                "reason": pause.reason,
                "problem": problem(pause.reason) or UNKNOWN_PROBLEM,
                "retry_at": pause.retry_at,
            }
            if pause
            else None,
        }
    }
