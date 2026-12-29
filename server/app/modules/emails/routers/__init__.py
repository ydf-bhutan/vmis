import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.capture import capture
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas import EmailJobRead, EmailQueueStats, JobStatus
from app.modules.emails.services.labels import read_jobs
from app.modules.emails.services.settings import effective_email_settings
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    mutation,
    now,
    require_actor_permission,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin/emails", tags=["Email delivery"])


@router.get(
    "",
    response_model=PaginatedApiResponse[EmailJobRead],
    summary="List email delivery metadata",
    description="Requires emails.read. Paginated metadata with the recipient's name, the kind of email and the problem in plain words; message bodies, contexts, tokens and SMTP settings are excluded.",
)
async def jobs(
    status: JobStatus | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("emails.read")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("emails.read")
    statement = select(EmailJob)
    if status:
        statement = statement.where(EmailJob.status == status)
    rows, meta = await paginate_statement(
        db, statement.order_by(EmailJob.created_at.desc(), EmailJob.id), pagination
    )
    return {"data": await read_jobs(db, rows), "meta": meta}


@router.get(
    "/stats",
    response_model=ApiResponse[EmailQueueStats],
    summary="Inspect email queue health",
    description="Requires emails.read. Counts by delivery state and oldest pending job; no outbound SMTP health request.",
)
async def stats(
    actor: WorkflowActor = Depends(require_actor_permission("emails.read")),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    actor.require("emails.read")
    counts = {
        status: count
        for status, count in await db.execute(
            select(EmailJob.status, func.count()).group_by(EmailJob.status)
        )
    }
    oldest = await db.scalar(
        select(func.min(EmailJob.created_at)).where(EmailJob.status == "PENDING")
    )
    outbox_counts = {
        status: count
        for status, count in await db.execute(
            select(WorkflowEvent.dispatch_status, func.count()).group_by(
                WorkflowEvent.dispatch_status
            )
        )
    }
    oldest_event = await db.scalar(
        select(func.min(WorkflowEvent.created_at)).where(
            WorkflowEvent.processed_at.is_(None)
        )
    )
    return {
        "data": EmailQueueStats(
            counts=counts,
            oldest_pending_at=oldest,
            outbox_counts=outbox_counts,
            oldest_undispatched_at=oldest_event,
            email_enabled=(await effective_email_settings(db, settings)).email_enabled,
        )
    }


async def manage(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, retry: bool
):
    actor.require("emails.manage")
    async with mutation(db):
        job = await db.scalar(
            select(EmailJob).where(EmailJob.id == identifier).with_for_update()
        )
        if not job:
            raise HTTPException(404, "Email job not found")
        if job.status not in ({"FAILED"} if retry else {"PENDING", "FAILED"}):
            raise HTTPException(
                409, "Email job cannot perform this action in its current state"
            )
        previous = job.status
        job.status = "PENDING" if retry else "CANCELLED"
        if retry:
            job.available_at, job.attempts, job.last_error_code = now(), 0, None
        await emit(
            db,
            actor,
            "email_job",
            identifier,
            "RETRIED" if retry else "CANCELLED",
            data={"status": job.status},
            recorder=capture,
            audit_changes={"previous_status": previous},
        )
    return (await read_jobs(db, [job]))[0]


@router.post(
    "/{job_id}/retry",
    response_model=ApiResponse[EmailJobRead],
    summary="Retry a failed email job",
    description="Requires emails.manage; FAILED only, otherwise 409. Resets attempts and backoff. Verification validity and reviewer authorization are checked again before sending.",
)
async def retry(
    job_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("emails.manage")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await manage(db, actor, job_id, True)}


@router.post(
    "/{job_id}/cancel",
    response_model=ApiResponse[EmailJobRead],
    summary="Cancel a queued email job",
    description="Requires emails.manage. PENDING/FAILED only; processing or accepted messages cannot be recalled and return 409. Records are retained.",
)
async def cancel(
    job_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("emails.manage")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await manage(db, actor, job_id, False)}
