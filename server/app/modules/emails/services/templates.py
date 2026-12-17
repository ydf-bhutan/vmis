import hashlib
import hmac
import re
import uuid
from dataclasses import replace
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate
from urllib.parse import urlencode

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
from app.modules.emails.templates import (
    account_action_email,
    event_facts,
    inline_images,
    notification_email,
    render_html,
    render_text,
    verification_email,
    with_notification_copy,
    workflow_email,
)
from app.modules.events.models import Event
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.notifications.schemas import NotificationContext
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.onboarding.services.email_verification import hash_code, token_for
from app.modules.users.models import User, UserProfile, UserStatus


class SuppressedEmail(Exception):
    """A queued email is no longer valid or authorized to send."""


EVENT_PATH = re.compile(r"/dashboard/(?:volunteer-)?events/([0-9a-f-]{36})")
CANCELLED_KEY = re.compile(r"event-cancelled:([0-9a-f-]{36})")


async def _first_name(db: AsyncSession, user_id: uuid.UUID | None) -> str | None:
    if user_id is None:
        return None
    row = (
        await db.execute(
            select(UserProfile.first_name, UserProfile.full_name).where(
                UserProfile.user_id == user_id
            )
        )
    ).one_or_none()
    words = ((row.first_name or row.full_name or "") if row else "").split()
    return words[0] if words else None


async def _event_facts(
    db: AsyncSession, notification: NotificationMessage
) -> tuple[tuple[str, str], ...]:
    """Current details for system event notices; never includes the meeting link."""
    if notification.type == "EVENT_CANCELLED":
        # Its button opens the events list because volunteers cannot open the event.
        match = CANCELLED_KEY.fullmatch(notification.idempotency_key)
    elif notification.type.startswith("EVENT_"):
        match = EVENT_PATH.fullmatch(notification.action_path or "")
    else:
        match = None
    if not match:
        return ()
    row = (
        await db.execute(
            select(
                Event.title,
                Event.start_at,
                Event.end_at,
                Event.timezone_name,
                Event.participation_format,
                Event.venue_name,
                Event.address,
            ).where(Event.id == uuid.UUID(match[1]))
        )
    ).one_or_none()
    return event_facts(*row) if row else ()


async def render(db: AsyncSession, job: EmailJob, settings: Settings) -> EmailMessage:
    action_url: str | None = settings.frontend_url + "/dashboard"
    action_label = "View in VMIS"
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
        content = account_action_email(
            account_action.purpose, link, account_action.expires_at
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
        content = verification_email(token, challenge.expires_at)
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
        content = workflow_email(
            domain,
            action,
            str(event.payload["entity_id"]),
            settings.frontend_url,
            psea_required=event.payload.get("psea_required") is True,
            psea_review=event.payload.get("psea_version") is not None
            and action == "REVIEW_REQUIRED",
        )
    elif job.template_name == "NOTIFICATION":
        notification_data = NotificationContext.model_validate(job.context)
        notification = await db.get(NotificationMessage, notification_data.message_id)
        receipt = await db.scalar(
            select(NotificationReceipt).where(
                NotificationReceipt.message_id == notification_data.message_id,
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
        action_url = (
            settings.frontend_url + notification.action_path
            if notification.action_path
            else None
        )
        content = notification_email(
            notification.email_subject or notification.title,
            notification.email_body or notification.body,
            action_url,
        )
        content = with_notification_copy(
            content, notification.type, await _event_facts(db, notification)
        )
    elif job.template_name == "TRANSACTIONAL":
        transactional = TransactionalContent.model_validate(job.context)
        # All mail uses the shared, escaped shell. Legacy HTML remains accepted
        # by the queue contract; the mandatory plain text is authoritative.
        content = notification_email(
            transactional.subject, transactional.text, action_url, action_label
        )
    else:
        raise SuppressedEmail("TEMPLATE_UNKNOWN")
    content = replace(content, first_name=await _first_name(db, job.recipient_user_id))
    message = EmailMessage()
    address = str(settings.email_from_address)
    message["From"] = Address(display_name=settings.email_from_name, addr_spec=address)
    message["To"] = job.recipient_email
    message["Subject"] = content.subject
    message["Date"] = formatdate(usegmt=True)
    message["Message-ID"] = f"<{job.id}@{address.rsplit('@', 1)[-1]}>"
    message.set_content(render_text(content, settings.frontend_url))
    message.add_alternative(render_html(content, settings.frontend_url), subtype="html")
    html_part = message.get_body(preferencelist=("html",))
    assert isinstance(html_part, EmailMessage)
    for name, image in inline_images().items():
        html_part.add_related(
            image, maintype="image", subtype="png", cid=f"<{name}@vmis>"
        )
    return message
