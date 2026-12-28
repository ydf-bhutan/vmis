"""One dispatcher owns workflow processing for all selected channels."""

import uuid

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas import EmailEnqueue
from app.modules.emails.services.dispatch import ENTITIES, NOTIFY_ACTIONS, reviewer_page
from app.modules.emails.services.queue import EmailService
from app.modules.emails.templates.content import owner_workflow_path
from app.modules.notifications.models import NotificationPreference
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.users.models import User, UserStatus

LABELS = {
    "portfolio_record": "skill or achievement submission",
    "organization_request": "organization request",
    "coordinator_application": "coordinator application",
    "volunteer_consent": "consent submission",
    "volunteer_application": "volunteer application",
    "organization_membership": "organization affiliation",
}
PATHS = {
    "portfolio_record": "/dashboard/skills-achievements-review",
    "organization_request": "/dashboard/organization-requests",
    "coordinator_application": "/dashboard/coordinator-applications",
    "volunteer_consent": "/dashboard/volunteer-consents",
    "volunteer_application": "/dashboard/volunteer-applications",
    "organization_membership": "/dashboard/organization-memberships",
}


def workflow_content(event: WorkflowEvent) -> tuple[str, str]:
    domain, _, action = event.topic.partition(".")
    if action == "REVIEW_REQUIRED" and event.payload.get("psea_version") is not None:
        return (
            "VMIS: PSEA certificate awaiting review",
            "Open the coordinator application to review the submitted certificate.",
        )
    if action.startswith("PSEA_"):
        outcome = {
            "PSEA_APPROVED": "approved",
            "PSEA_REVISION_REQUESTED": "needs changes",
            "PSEA_REJECTED": "rejected",
        }[action]
        return (
            f"VMIS: PSEA certificate {outcome}",
            "Open your coordinator application to see the decision and next steps.",
        )
    if (
        domain == "coordinator_application"
        and action == "APPROVED"
        and event.payload.get("psea_required")
    ):
        return (
            "VMIS: Coordinator application approved",
            "Your application is approved. Open My coordinator applications to submit your PSEA certificate.",
        )
    label = LABELS[domain]
    outcome = action.lower().replace("_", " ")
    return (
        f"VMIS: {label} {outcome}",
        f"A {label} is awaiting your review. Sign in to review it within your assigned scope."
        if action == "REVIEW_REQUIRED"
        else f"Your {label} has an update: {outcome}. Sign in to view the details.",
    )


async def dispatch_event(
    db: AsyncSession, event: WorkflowEvent, settings: Settings
) -> tuple[int, bool]:
    if event.topic == "email.VERIFICATION_REQUESTED":
        challenge = await db.get(
            EmailVerification, uuid.UUID(event.payload["verification_id"])
        )
        user = await db.get(User, challenge.user_id) if challenge else None
        if (
            not challenge
            or not user
            or user.status != UserStatus.ACTIVE
            or user.email_verified_at
            or user.email != challenge.email
            or challenge.consumed_at
            or challenge.expires_at <= now()
        ):
            return 0, True
        await EmailService(db).enqueue(
            EmailEnqueue(
                recipient_email=user.email,
                recipient_user_id=user.id,
                workflow_event_id=event.id,
                template_name="EMAIL_VERIFICATION",
                context={"verification_id": str(challenge.id), "user_id": str(user.id)},
                idempotency_key=f"event:{event.id}:user:{user.id}",
            )
        )
        return 1, True
    domain, _, action = event.topic.partition(".")
    if domain not in ENTITIES or action not in NOTIFY_ACTIONS | {"REVIEW_REQUIRED"}:
        return 0, True
    if action == "REVIEW_REQUIRED":
        recipients, cursor, more = await reviewer_page(
            db,
            event,
            settings,
            after=event.notification_cursor,
            limit=settings.notification_batch_size,
        )
        if cursor:
            event.notification_cursor = cursor
    else:
        user = (
            await db.get(User, event.recipient_user_id)
            if event.recipient_user_id
            else None
        )
        recipients, more = (
            ([user] if user and user.status == UserStatus.ACTIVE else []),
            False,
        )
    title, body = workflow_content(event)
    if recipients:
        # Retain the established WORKFLOW_NOTIFICATION email template/keys so queued
        # legacy messages and late scope suppression continue to work unchanged.
        await NotificationService(db).send(
            NotificationSend(
                type=event.topic,
                category="WORKFLOW",
                title=title,
                body=body,
                action_path=(
                    f"{PATHS[domain]}/{event.payload['entity_id']}"
                    if domain in {"organization_membership", "volunteer_application"}
                    else f"/dashboard/coordinator-applications/{event.payload['entity_id']}"
                    if event.payload.get("psea_version") is not None
                    else PATHS[domain]
                )
                if action == "REVIEW_REQUIRED"
                else f"/dashboard/my-coordinator-applications/{event.payload['entity_id']}"
                if action.startswith("PSEA_")
                else owner_workflow_path(domain, str(event.payload["entity_id"])),
                channels=["IN_APP"],
                recipient_ids=[user.id for user in recipients],
                idempotency_key=f"workflow-inbox:{event.id}",
            ),
            workflow_event_id=event.id,
        )
        preferences = {
            p.user_id: p
            for p in await db.scalars(
                select(NotificationPreference).where(
                    NotificationPreference.user_id.in_(
                        [user.id for user in recipients]
                    ),
                    NotificationPreference.category == "WORKFLOW",
                )
            )
        }
        await EmailService(db).enqueue_many(
            [
                EmailEnqueue(
                    recipient_email=user.email,
                    recipient_user_id=user.id,
                    workflow_event_id=event.id,
                    template_name="WORKFLOW_NOTIFICATION",
                    context={"event_id": str(event.id)},
                    idempotency_key=f"event:{event.id}:user:{user.id}",
                )
                for user in recipients
                if user.id not in preferences or preferences[user.id].email
            ]
        )
    return len(recipients), not more


async def dispatch_batch(
    db: AsyncSession, settings: Settings, *, verification_only: bool | None = None
) -> int:
    pending = select(WorkflowEvent).where(WorkflowEvent.processed_at.is_(None))
    if verification_only is True:
        pending = pending.where(WorkflowEvent.topic == "email.VERIFICATION_REQUESTED")
    elif verification_only is False:
        pending = pending.where(WorkflowEvent.topic != "email.VERIFICATION_REQUESTED")
    events = list(
        await db.scalars(
            pending.order_by(WorkflowEvent.created_at, WorkflowEvent.id)
            .limit(settings.notification_batch_size)
            .with_for_update(skip_locked=True)
        )
    )
    for event in events:
        try:
            async with db.begin_nested():
                count, done = await dispatch_event(db, event, settings)
            event.notification_recipient_count += count
            event.dispatch_status = (
                "QUEUED" if event.notification_recipient_count else "IGNORED"
            )
            if done:
                event.processed_at = now()
                # Earlier pages may finish while fanout is still running. Mark
                # delivery complete only after the last page and all SMTP jobs.
                unfinished = await db.scalar(
                    select(
                        exists().where(
                            EmailJob.workflow_event_id == event.id,
                            EmailJob.status != "SENT",
                        )
                    )
                )
                sent = await db.scalar(
                    select(exists().where(EmailJob.workflow_event_id == event.id))
                )
                if sent and not unfinished:
                    event.delivered_at = now()
        except (ValueError, KeyError, TypeError):
            event.dispatch_status, event.dispatch_error_code, event.processed_at = (
                "FAILED",
                "INVALID_EVENT",
                now(),
            )
    await db.commit()
    return len(events)
