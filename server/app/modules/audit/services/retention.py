"""Versioned policy and resumable audit-only cleanup."""

import logging
import uuid
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import (
    AuditCleanupRun,
    AuditLog,
    AuditRetentionSettings,
)
from app.modules.audit.schemas.audit_log import (
    CleanupRunRead,
    RetentionOptions,
    RetentionPreview,
    RetentionRead,
    RetentionUpdate,
)
from app.modules.audit.services.capture import AuditRecorder, capture
from app.modules.audit.services.snapshots import correlation
from app.modules.onboarding.services.common import WorkflowActor, mutation, now

POLICY_ID = uuid.UUID(int=1)
LOCK_KEY = 90721023
BATCH_SIZE = 500
BATCHES_PER_TICK = 10
SYSTEM = "VMIS audit cleanup worker"
logger = logging.getLogger(__name__)


def next_run(schedule: str, current: datetime) -> datetime:
    hour = current.replace(minute=0, second=0, microsecond=0)
    if schedule == "hourly":
        return hour + timedelta(hours=1)
    midnight = hour.replace(hour=0)
    return midnight + timedelta(
        days=7 - midnight.weekday() if schedule == "weekly" else 1
    )


def options(policy: AuditRetentionSettings | None) -> RetentionOptions:
    return (
        RetentionOptions.model_validate(policy, from_attributes=True)
        if policy
        else RetentionOptions()
    )


async def settings(
    db: AsyncSession, policy: AuditRetentionSettings | None
) -> RetentionRead:
    query = select(AuditCleanupRun).order_by(AuditCleanupRun.started_at.desc()).limit(1)
    last = await db.scalar(query)
    successful = (
        last
        if last and last.status == "succeeded"
        else await db.scalar(query.where(AuditCleanupRun.status == "succeeded"))
    )
    return RetentionRead(
        **options(policy).model_dump(),
        version=policy.version if policy else 0,
        updated_at=policy.updated_at if policy else None,
        next_run_at=policy.next_run_at if policy else None,
        last_run=CleanupRunRead.model_validate(last, from_attributes=True)
        if last
        else None,
        last_successful_run=CleanupRunRead.model_validate(
            successful, from_attributes=True
        )
        if successful
        else None,
    )


def eligibility(cutoff: datetime):
    return AuditLog.created_at < cutoff


async def preview(db: AsyncSession, draft: RetentionOptions) -> RetentionPreview:
    cutoff = now() - timedelta(days=draft.retention_days)
    count = await db.scalar(
        select(func.count()).select_from(AuditLog).where(eligibility(cutoff))
    )
    return RetentionPreview(cutoff=cutoff, eligible_count=count or 0)


async def running(db: AsyncSession) -> AuditCleanupRun | None:
    return await db.scalar(
        select(AuditCleanupRun).where(AuditCleanupRun.status == "running").limit(1)
    )


async def finish(
    db: AsyncSession, run: AuditCleanupRun, *, cancelled: bool = False
) -> None:
    run.status = "cancelled" if cancelled else "succeeded"
    run.finished_at = now()
    run.failure_code = None
    token = correlation.set(run.id)
    try:
        await capture(
            db,
            actor_user_id=None,
            system_name=SYSTEM,
            action="AUDIT_CLEANUP_CANCELLED"
            if cancelled
            else "AUDIT_CLEANUP_COMPLETED",
            entity_type="audit_log_settings",
            entity_id=POLICY_ID,
            changes={"deleted_count": run.deleted_count, "version": run.policy_version},
            outcome="denied" if cancelled else "succeeded",
            reason_code="POLICY_CHANGED" if cancelled else None,
        )
    finally:
        correlation.reset(token)


async def save(
    db: AsyncSession,
    actor: WorkflowActor,
    data: RetentionUpdate,
    *,
    recorder: AuditRecorder = capture,
) -> RetentionRead:
    async with mutation(db):
        await db.execute(select(func.pg_advisory_xact_lock(LOCK_KEY)))
        policy = await db.get(AuditRetentionSettings, 1, populate_existing=True)
        version = policy.version if policy else 0
        if data.version != version:
            raise HTTPException(
                409, "Retention settings changed. Reload before saving."
            )
        previous = options(policy)
        proposed = RetentionOptions.model_validate(data.model_dump())
        if policy and previous == proposed:
            return await settings(db, policy)
        if (
            (data.enabled and not previous.enabled)
            or data.retention_days < previous.retention_days
        ) and not data.confirm_expiration:
            raise HTTPException(
                422, "Review the cleanup preview and confirm the effect before saving."
            )
        if policy is None:
            policy = AuditRetentionSettings(id=1)
            db.add(policy)
        current = now()
        policy.version = version + 1
        policy.retention_days, policy.enabled, policy.schedule = (
            data.retention_days,
            data.enabled,
            data.schedule,
        )
        policy.updated_at = current
        policy.next_run_at = next_run(data.schedule, current) if data.enabled else None
        if (run := await running(db)) is not None:
            await finish(db, run, cancelled=True)
        await recorder(
            db,
            actor_user_id=actor.user_id,
            actor_roles=actor.roles,
            action="AUDIT_RETENTION_UPDATED",
            entity_type="audit_log_settings",
            entity_id=POLICY_ID,
            changes={
                "before": previous.model_dump(),
                "after": proposed.model_dump(),
                "version": policy.version,
            },
        )
        return await settings(db, policy)


async def run_due_cleanup(db: AsyncSession) -> None:
    """Progress and deleted rows commit together. Every batch rechecks policy."""
    run_id = None
    try:
        for _ in range(BATCHES_PER_TICK + 1):
            async with db.begin():
                locked = await db.scalar(
                    select(func.pg_try_advisory_xact_lock(LOCK_KEY))
                )
                if not locked:
                    return
                policy = await db.get(AuditRetentionSettings, 1, populate_existing=True)
                if policy is None or not policy.enabled:
                    return
                current = now()
                run = await running(db)
                if run is None:
                    if policy.next_run_at is None or policy.next_run_at > current:
                        return
                    run = AuditCleanupRun(
                        policy_version=policy.version,
                        scheduled_for=policy.next_run_at,
                        started_at=current,
                        cutoff=current - timedelta(days=policy.retention_days),
                        status="running",
                        deleted_count=0,
                    )
                    db.add(run)
                    await db.flush()
                    policy.next_run_at = next_run(policy.schedule, current)
                    run_id = run.id
                    continue
                run_id = run.id
                if run.policy_version != policy.version:
                    await finish(db, run, cancelled=True)
                    return
                eligible = (
                    select(AuditLog.id)
                    .where(eligibility(run.cutoff))
                    .order_by(AuditLog.created_at, AuditLog.id)
                    .limit(BATCH_SIZE)
                )
                identifiers = await db.scalars(
                    delete(AuditLog)
                    .where(AuditLog.id.in_(eligible))
                    .returning(AuditLog.id)
                )
                count = len(identifiers.all())
                run.deleted_count += count
                run.failure_code = None
                if count < BATCH_SIZE:
                    await finish(db, run)
                    return
    except Exception:
        logger.error("audit_cleanup_failed run_id=%s", run_id)
        if run_id:
            try:
                async with db.begin():
                    await db.execute(select(func.pg_advisory_xact_lock(LOCK_KEY)))
                    failed = await db.get(
                        AuditCleanupRun, run_id, populate_existing=True
                    )
                    if (
                        failed
                        and failed.status == "running"
                        and failed.failure_code is None
                    ):
                        failed.failure_code = "BATCH_FAILED_WILL_RETRY"
                        token = correlation.set(failed.id)
                        try:
                            await capture(
                                db,
                                actor_user_id=None,
                                system_name=SYSTEM,
                                action="AUDIT_CLEANUP_BATCH_FAILED",
                                entity_type="audit_log_settings",
                                entity_id=POLICY_ID,
                                changes={"deleted_count": failed.deleted_count},
                                outcome="failed",
                                reason_code=failed.failure_code,
                            )
                        finally:
                            correlation.reset(token)
            except Exception:  # noqa: BLE001 - Preserve the original error if reporting also fails.
                logger.error(
                    "audit_cleanup_failure_status_unavailable run_id=%s", run_id
                )
        raise
