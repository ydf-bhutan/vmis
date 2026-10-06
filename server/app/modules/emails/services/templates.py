import hashlib
import hmac
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate
from html import escape
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas import (
    TransactionalContent,
    VerificationContext,
    WorkflowContext,
)
from app.modules.emails.services.dispatch import reviewers
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.onboarding.services.email_verification import token_for
from app.modules.users.models import User, UserStatus


class SuppressedEmail(Exception):
    """A queued email is no longer valid or authorized to send."""


async def render(db: AsyncSession, job: EmailJob, settings: Settings) -> EmailMessage:
    if job.recipient_user_id:
        user = await db.get(User, job.recipient_user_id)
        if (
            not user
            or user.status != UserStatus.ACTIVE
            or user.email != job.recipient_email
        ):
            raise SuppressedEmail("RECIPIENT_CHANGED")
    elif job.template_name != "TRANSACTIONAL":
        raise SuppressedEmail("RECIPIENT_REMOVED")
    if job.template_name == "EMAIL_VERIFICATION":
        data = VerificationContext.model_validate(job.context)
        challenge = await db.get(EmailVerification, data.verification_id)
        user = await db.get(User, data.user_id)
        if (
            not challenge
            or not user
            or challenge.user_id != user.id
            or job.recipient_user_id != user.id
            or challenge.email != job.recipient_email
            or user.email_verified_at
            or challenge.consumed_at
            or challenge.expires_at <= now()
        ):
            raise SuppressedEmail("CHALLENGE_NOT_CURRENT")
        token = token_for(challenge.id, settings)
        if not hmac.compare_digest(
            challenge.token_hash, hashlib.sha256(token.encode()).hexdigest()
        ):
            raise SuppressedEmail("CHALLENGE_KEY_CHANGED")
        subject = "Verify your VMIS email address"
        expires = challenge.expires_at.astimezone(ZoneInfo("Asia/Thimphu")).isoformat()
        text = f"Verify your email address in VMIS using this token:\n\n{token}\n\nVerification reference: {challenge.id}\nExpires: {expires}\n\nIf you did not request this, you can ignore this email."
        content = TransactionalContent(subject=subject, text=text)
    elif job.template_name == "WORKFLOW_NOTIFICATION":
        workflow_data = WorkflowContext.model_validate(job.context)
        event = await db.get(WorkflowEvent, workflow_data.event_id)
        if not event:
            raise SuppressedEmail("EVENT_REMOVED")
        if (
            not event.topic.endswith(".REVIEW_REQUIRED")
            and event.recipient_user_id != job.recipient_user_id
        ):
            raise SuppressedEmail("NOTIFICATION_OWNER_CHANGED")
        if event.topic.endswith(".REVIEW_REQUIRED") and job.recipient_user_id not in {
            u.id for u in await reviewers(db, event, settings)
        }:
            raise SuppressedEmail("REVIEW_NO_LONGER_AUTHORIZED")
        domain, _, action = event.topic.partition(".")
        label = {
            "organization_request": "organization request",
            "coordinator_application": "coordinator application",
            "volunteer_consent": "consent submission",
            "organization_membership": "organization affiliation",
        }[domain]
        outcome = action.lower().replace("_", " ")
        content = TransactionalContent(
            subject=f"VMIS: {label} {outcome}",
            text=f"Your VMIS {label} has an update: {outcome}.\n\nReturn to VMIS to view the details.\nReference: {event.payload['entity_id']}"
            if action != "REVIEW_REQUIRED"
            else f"A VMIS {label} is awaiting your review.\n\nSign in to VMIS to review it within your assigned scope.\nReference: {event.payload['entity_id']}",
        )
    elif job.template_name == "TRANSACTIONAL":
        content = TransactionalContent.model_validate(job.context)
    else:
        raise SuppressedEmail("TEMPLATE_UNKNOWN")
    message = EmailMessage()
    address = str(settings.email_from_address)
    message["From"] = Address(display_name=settings.email_from_name, addr_spec=address)
    message["To"] = job.recipient_email
    message["Subject"] = content.subject
    message["Date"] = formatdate(usegmt=True)
    message["Message-ID"] = f"<{job.id}@{address.rsplit('@', 1)[-1]}>"
    message.set_content(content.text)
    message.add_alternative(
        content.html
        or f"<html><body><pre style='white-space:pre-wrap;font-family:Arial'>{escape(content.text)}</pre></body></html>",
        subtype="html",
    )
    return message
