import hashlib
import hmac
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.account_link_tokens import token_for as account_token_for
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas import (
    AccountActionContext,
    TransactionalContent,
    VerificationContext,
    WorkflowContext,
)
from app.modules.emails.services.dispatch import reviewers
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.notifications.schemas import NotificationContext
from app.modules.notifications.services.email_template import email_html
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.onboarding.services.email_verification import hash_code, token_for
from app.modules.users.models import User, UserStatus


class SuppressedEmail(Exception):
    """A queued email is no longer valid or authorized to send."""


async def render(db: AsyncSession, job: EmailJob, settings: Settings) -> EmailMessage:
    action_url = settings.frontend_url + "/dashboard"
    action_label = "Open VMIS"
    if job.recipient_user_id:
        user = await db.get(User, job.recipient_user_id)
        if (
            not user
            or user.deleted_at is not None
            or (
                user.status != UserStatus.ACTIVE
                and not (
                    job.template_name == "ACCOUNT_ACTION"
                    and user.status == UserStatus.PENDING
                )
            )
            or user.email != job.recipient_email
        ):
            raise SuppressedEmail("RECIPIENT_CHANGED")
    elif job.template_name != "TRANSACTIONAL":
        raise SuppressedEmail("RECIPIENT_REMOVED")
    if job.template_name == "ACCOUNT_ACTION":
        account_data = AccountActionContext.model_validate(job.context)
        account_action = await db.get(AccountActionToken, account_data.token_id)
        user = await db.get(User, job.recipient_user_id)
        if (
            not account_action
            or not user
            or account_action.user_id != user.id
            or account_action.used_at
            or account_action.expires_at <= now()
            or (
                account_action.purpose == "INVITATION"
                and user.status != UserStatus.PENDING
            )
            or (
                account_action.purpose == "RECOVERY"
                and user.status != UserStatus.ACTIVE
            )
        ):
            raise SuppressedEmail("ACCOUNT_LINK_NOT_CURRENT")
        token = account_token_for(account_action.id, settings)
        if not hmac.compare_digest(
            account_action.token_hash, hashlib.sha256(token.encode()).hexdigest()
        ):
            raise SuppressedEmail("CHALLENGE_KEY_CHANGED")
        link = settings.frontend_url + "/set-password?" + urlencode({"token": token})
        action_url, action_label = (
            link,
            "Set up account"
            if account_action.purpose == "INVITATION"
            else "Reset password",
        )
        content = TransactionalContent(
            subject="Set up your VMIS account"
            if account_action.purpose == "INVITATION"
            else "Reset your VMIS password",
            text=f"Open this link to set your VMIS password:\n\n{link}\n\nThis link expires at {account_action.expires_at.isoformat()}. If you did not request it, ignore this email.",
        )
    elif job.template_name == "EMAIL_VERIFICATION":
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
            challenge.token_hash, hash_code(challenge.id, token, settings)
        ):
            raise SuppressedEmail("CHALLENGE_KEY_CHANGED")
        subject = "Verify your VMIS email address"
        expires = challenge.expires_at.astimezone(ZoneInfo("Asia/Thimphu")).isoformat()
        text = f"Your VMIS email verification code is:\n\n{token}\n\nEnter this six-digit code in VMIS. It expires at {expires} and can only be used once. Do not share this code.\n\nIf you did not request this, you can ignore this email."
        content = TransactionalContent(subject=subject, text=text)
    elif job.template_name == "WORKFLOW_NOTIFICATION":
        preference = await db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == job.recipient_user_id,
                NotificationPreference.category == "WORKFLOW",
            )
        )
        if preference and not preference.email:
            raise SuppressedEmail("PREFERENCE_DISABLED")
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
            u.id
            for u in await reviewers(
                db, event, settings, recipient_id=job.recipient_user_id
            )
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
    elif job.template_name == "NOTIFICATION":
        data = NotificationContext.model_validate(job.context)
        notification = await db.get(NotificationMessage, data.message_id)
        receipt = await db.scalar(
            select(NotificationReceipt).where(
                NotificationReceipt.message_id == data.message_id,
                NotificationReceipt.user_id == job.recipient_user_id,
            )
        )
        if (
            not notification
            or not receipt
            or (notification.expires_at and notification.expires_at <= now())
        ):
            raise SuppressedEmail("NOTIFICATION_UNAVAILABLE")
        preference = await db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == job.recipient_user_id,
                NotificationPreference.category == notification.category,
            )
        )
        if notification.category != "SYSTEM" and preference and not preference.email:
            raise SuppressedEmail("PREFERENCE_DISABLED")
        content = TransactionalContent(
            subject=notification.email_subject or notification.title,
            text=notification.email_body or notification.body,
        )
        action_url = (
            settings.frontend_url + notification.action_path
            if notification.action_path
            else None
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
        or email_html(
            content.subject,
            content.text,
            action_url=action_url,
            action_label=action_label,
        ),
        subtype="html",
    )
    return message
