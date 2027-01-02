"""Notice notification and email delivery problems and tell the people who can fix them in-app."""

import logging
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.emails.models import EmailJob, EmailSenderPause
from app.modules.emails.services.quota import SENDER_FAILURES, sender_scope
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.models import WorkflowEvent
from app.modules.permissions.repositories import permission_users
from app.modules.users.models import User, UserStatus

logger = logging.getLogger("vmis.notifications")

STUCK_AFTER = timedelta(minutes=10)
LIMITED_AFTER = timedelta(hours=6)
FAILED_WITHIN = timedelta(hours=1)
REPEAT_ALERT_SECONDS = 6 * 3600
# Problems that stop all email, so the public health check reports them too.
OUTAGES = {"paused", "stalled"}
# A wrong address concerns one person, not the mail service.
EXPECTED_FAILURES = ("SMTP_RECIPIENT_REJECTED",)

# Fixed text: a repeat inside the same period must match the stored message.
ALERTS = {
    "paused": (
        "Emails are not being sent",
        "The mail server is unreachable or is refusing the VMIS sender. Waiting emails are kept and will be sent once it accepts them again. Check the sender details in Email Settings.",
    ),
    "stalled": (
        "Emails are not being sent",
        "Emails have been waiting for more than 10 minutes and none have gone out. Ask your system administrator to check the email workers.",
    ),
    "disabled": (
        "Email delivery is turned off",
        "Emails are waiting, but delivery is turned off or the saved SMTP password cannot be used. Check Email Settings.",
    ),
    "limited": (
        "The email sending limit is delaying messages",
        "Some emails have waited more than 6 hours because the sending limit was reached. Check the limits in Email Settings.",
    ),
    "events_delayed": (
        "Some notifications are delayed",
        "One or more updates have waited more than 10 minutes to be sent and are still being retried. Ask your system administrator to check the notification worker.",
    ),
    "events_failed": (
        "Some notifications could not be sent",
        "One or more updates failed in the last hour and will not be retried. Ask your system administrator to check the notification worker.",
    ),
    "failed": (
        "Some emails could not be sent",
        "One or more emails failed in the last hour and will not be retried automatically. Check the delivery counts in Email Settings.",
    ),
}


async def delivery_issues(
    db: AsyncSession, settings: Settings, current: datetime
) -> set[str]:
    async def found(*conditions) -> bool:
        return bool(await db.scalar(select(EmailJob.id).where(*conditions).limit(1)))

    pending = EmailJob.status == "PENDING"
    issues = set()
    if await db.scalar(
        select(WorkflowEvent.id)
        .where(
            WorkflowEvent.processed_at.is_(None),
            WorkflowEvent.created_at <= current - STUCK_AFTER,
        )
        .limit(1)
    ):
        issues.add("events_delayed")
    if await db.scalar(
        select(WorkflowEvent.id)
        .where(
            WorkflowEvent.dispatch_status == "FAILED",
            WorkflowEvent.processed_at > current - FAILED_WITHIN,
            # Retries last about three hours; this keeps the search indexed.
            WorkflowEvent.created_at > current - timedelta(days=1),
        )
        .limit(1)
    ):
        issues.add("events_failed")
    if await found(
        EmailJob.status == "FAILED",
        EmailJob.updated_at > current - FAILED_WITHIN,
        or_(
            EmailJob.last_error_code.is_(None),
            EmailJob.last_error_code.not_in(EXPECTED_FAILURES),
        ),
    ):
        issues.add("failed")
    if await found(
        pending,
        EmailJob.last_error_code == "RATE_LIMITED",
        EmailJob.created_at <= current - LIMITED_AFTER,
    ):
        issues.add("limited")
    overdue = await found(pending, EmailJob.available_at <= current - STUCK_AFTER)
    if not settings.email_enabled:
        # Development commonly runs without email on purpose.
        if overdue and settings.app_env == "production":
            issues.add("disabled")
        return issues
    if await db.get(EmailSenderPause, sender_scope(settings)):
        # Retries keep moving available_at, so measure from when the job was queued.
        if overdue or await found(
            pending,
            EmailJob.last_error_code.in_(SENDER_FAILURES),
            EmailJob.created_at <= current - STUCK_AFTER,
        ):
            issues.add("paused")
    elif (
        overdue
        # A long queue at the sending limit is slow but still moving.
        and not await found(pending, EmailJob.last_error_code == "RATE_LIMITED")
        and not await found(
            EmailJob.status == "SENT", EmailJob.sent_at > current - STUCK_AFTER
        )
    ):
        issues.add("stalled")
    return issues


async def report_delivery_issues(
    db: AsyncSession, issues: set[str], current: datetime
) -> None:
    """Alert email managers at most once per problem every six hours."""
    if not issues:
        return
    managers = list(
        await db.scalars(
            select(User.id)
            .where(
                User.id.in_(permission_users("email_delivery.manage")),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
            )
            .order_by(User.id)
            .limit(500)
        )
    )
    period = int(current.timestamp()) // REPEAT_ALERT_SECONDS
    for issue in sorted(issues):
        logger.error("email_delivery_problem issue=%s", issue)
        if managers:
            title, body = ALERTS[issue]
            await NotificationService(db).send(
                NotificationSend(
                    type="EMAIL_DELIVERY_PROBLEM",
                    category="SYSTEM",
                    title=title,
                    body=body,
                    channels=["IN_APP"],
                    recipient_ids=managers,
                    action_path="/dashboard/email-settings",
                    idempotency_key=f"email-alert:{issue}:{period}",
                )
            )
    await db.commit()
