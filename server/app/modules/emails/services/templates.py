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
    AccountNoticeContext,
    DecisionDigestContext,
    EventReminderContext,
    EventUpdateContext,
    ReviewDigestContext,
    TransactionalContent,
    VerificationContext,
    WorkflowContext,
)
from app.modules.emails.services.dispatch import review_reference, reviewers
from app.modules.emails.templates import (
    EmailTemplate,
    account_action_email,
    account_notice_email,
    decision_digest_email,
    event_facts,
    event_reminders_email,
    inline_images,
    notification_email,
    render_html,
    render_text,
    review_digest_email,
    verification_email,
    with_notification_copy,
    workflow_email,
)
from app.modules.events.models import Event, EventRegistration, EventReport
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


EVENT_PATH = re.compile(
    r"/dashboard/(?:volunteer-)?events/([0-9a-f-]{36})(?:\?tab=report)?"
)
CANCELLED_KEY = re.compile(r"event-cancelled:([0-9a-f-]{36})")
# These notices only make sense while the volunteer still holds this place.
PLACE_NOTICES = {
    "EVENT_DETAILS_UPDATED": "REGISTERED",
    "EVENT_WAITLIST_PROMOTED": "REGISTERED",
}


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


async def _require_place(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID | None, status: str
) -> None:
    """Drop the email if the event is over or cancelled, or the volunteer has left."""
    if not await db.scalar(
        select(EventRegistration.id)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            Event.id == event_id,
            Event.status == "OPEN",
            Event.cancelled_at.is_(None),
            Event.end_at > now(),
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == status,
        )
    ):
        raise SuppressedEmail("EVENT_NOTICE_NOT_CURRENT")


async def _require_current_event(
    db: AsyncSession, job: EmailJob, notification: NotificationMessage
) -> None:
    if notification.type == "EVENT_CANCELLED":
        # Useful until the event would have ended, including on its later days.
        match = CANCELLED_KEY.fullmatch(notification.idempotency_key)
        if match and await db.scalar(
            select(Event.id).where(
                Event.id == uuid.UUID(match[1]), Event.end_at <= now()
            )
        ):
            raise SuppressedEmail("EVENT_NOTICE_NOT_CURRENT")
    elif notification.type == "EVENT_REPORT_RETURN":
        match = EVENT_PATH.fullmatch(notification.action_path or "")
        if match and await db.scalar(
            select(EventReport.id).where(
                EventReport.event_id == uuid.UUID(match[1]),
                EventReport.status == "SUBMITTED",
            )
        ):
            raise SuppressedEmail("EVENT_NOTICE_NOT_CURRENT")  # Already corrected.
    elif status := PLACE_NOTICES.get(notification.type):
        match = EVENT_PATH.fullmatch(notification.action_path or "")
        if match:
            await _require_place(db, uuid.UUID(match[1]), job.recipient_user_id, status)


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


async def _event_reminder(
    db: AsyncSession, job: EmailJob, settings: Settings
) -> EmailTemplate:
    """List only events that are still ahead and still have this volunteer's place."""
    if await db.scalar(
        select(NotificationPreference.id).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "EVENT",
            NotificationPreference.email.is_(False),
        )
    ):
        raise SuppressedEmail("PREFERENCE_DISABLED")
    current = []
    for message_id in EventReminderContext.model_validate(job.context).message_ids:
        message = await db.get(NotificationMessage, message_id)
        match = EVENT_PATH.fullmatch(message.action_path or "") if message else None
        if not message or not match:
            continue
        if await db.scalar(
            select(EventRegistration.id)
            .join(Event, Event.id == EventRegistration.event_id)
            .where(
                Event.id == uuid.UUID(match[1]),
                Event.status == "OPEN",
                Event.cancelled_at.is_(None),
                Event.start_at > now(),
                EventRegistration.volunteer_user_id == job.recipient_user_id,
                EventRegistration.status == "REGISTERED",
            )
        ):
            current.append((message, await _event_facts(db, message)))
    if not current:
        raise SuppressedEmail("REMINDER_NOT_CURRENT")
    if len(current) > 1:
        return event_reminders_email(
            [
                (facts, settings.frontend_url + str(message.action_path))
                for message, facts in current
            ]
        )
    message, facts = current[0]
    content = notification_email(
        message.email_subject or message.title,
        message.email_body or message.body,
        settings.frontend_url + str(message.action_path),
    )
    return with_notification_copy(content, message.type, facts)


async def _event_update(
    db: AsyncSession, job: EmailJob, settings: Settings
) -> EmailTemplate:
    """Describe every edit made while the email waited, with the current details."""
    if await db.scalar(
        select(NotificationPreference.id).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "EVENT",
            NotificationPreference.email.is_(False),
        )
    ):
        raise SuppressedEmail("PREFERENCE_DISABLED")
    context = EventUpdateContext.model_validate(job.context)
    await _require_place(db, context.event_id, job.recipient_user_id, "REGISTERED")
    messages = [
        message
        for message_id in context.message_ids
        if (message := await db.get(NotificationMessage, message_id))
    ]
    if not messages:
        raise SuppressedEmail("NOTIFICATION_UNAVAILABLE")
    latest = messages[-1]
    changes = dict.fromkeys(message.email_body or message.body for message in messages)
    content = notification_email(
        latest.email_subject or latest.title,
        "\n\n".join(changes),
        settings.frontend_url + str(latest.action_path),
    )
    return with_notification_copy(content, latest.type, await _event_facts(db, latest))


async def _decision_digest(
    db: AsyncSession, job: EmailJob, settings: Settings
) -> EmailTemplate:
    """List the latest decision on each of this person's submissions."""
    if await db.scalar(
        select(NotificationPreference.id).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "WORKFLOW",
            NotificationPreference.email.is_(False),
        )
    ):
        raise SuppressedEmail("PREFERENCE_DISABLED")
    latest: dict[tuple[str, str], EmailTemplate] = {}
    for event_id in DecisionDigestContext.model_validate(job.context).event_ids:
        event = await db.get(WorkflowEvent, event_id)
        if event is None or event.recipient_user_id != job.recipient_user_id:
            continue
        domain, _, action = event.topic.partition(".")
        reference = str(event.payload["entity_id"])
        # A second decision on the same submission replaces the first.
        latest.pop((domain, reference), None)
        latest[domain, reference] = workflow_email(
            domain,
            action,
            reference,
            settings.frontend_url,
            psea_required=event.payload.get("psea_required") is True,
        )
    if not latest:
        raise SuppressedEmail("NOTIFICATION_OWNER_CHANGED")
    decisions = list(latest.values())
    if len(decisions) == 1:
        return decisions[0]
    return decision_digest_email(decisions, settings.frontend_url)


async def _review_digest(
    db: AsyncSession, job: EmailJob, settings: Settings, *, reminder: bool = False
) -> EmailTemplate:
    """List only items that still need this reviewer's decision."""
    preference = await db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "WORKFLOW",
        )
    )
    if preference and not preference.email:
        raise SuppressedEmail("PREFERENCE_DISABLED")
    items: list[tuple[str, str, bool]] = []
    for event_id in ReviewDigestContext.model_validate(job.context).event_ids:
        event = await db.get(WorkflowEvent, event_id)
        if event is None:
            continue
        item = (
            event.topic.partition(".")[0],
            review_reference(event),
            event.payload.get("psea_version") is not None,
        )
        # A resubmission inside the waiting period refers to the same item.
        if item not in items and await reviewers(
            db, event, settings, recipient_id=job.recipient_user_id
        ):
            items.append(item)
    if not items:
        raise SuppressedEmail("REVIEW_NO_LONGER_AUTHORIZED")
    if len(items) == 1 and not reminder:
        domain, reference, psea = items[0]
        return workflow_email(
            domain,
            "REVIEW_REQUIRED",
            reference,
            settings.frontend_url,
            psea_review=psea,
        )
    return review_digest_email(items, settings.frontend_url, reminder=reminder)


def _require_current_account(user: User | None, job: EmailJob) -> None:
    """Only the account's present owner is emailed, with three narrow exceptions.

    A deactivated or deleted account is told so, and a replaced address is told
    once. None of these emails has a link, code or private details.
    """
    notice = (
        AccountNoticeContext.model_validate(job.context).notice
        if job.template_name == "ACCOUNT_NOTICE"
        else None
    )
    about_deletion = notice in {"DELETED_BY_ADMIN", "DELETED_BY_OWNER"}
    if user is None or (user.deleted_at is not None) != about_deletion:
        raise SuppressedEmail("RECIPIENT_CHANGED")
    same_address = user.email == job.recipient_email
    if notice == "EMAIL_REPLACED":
        current = not same_address  # Nothing to tell if it was changed back.
    elif about_deletion:
        current = same_address
    elif notice == "DEACTIVATED":
        current = same_address and user.status == UserStatus.DEACTIVATED
    elif job.template_name == "ACCOUNT_ACTION":
        current = same_address and user.status in {
            UserStatus.ACTIVE,
            UserStatus.PENDING,
        }
    else:
        current = same_address and user.status == UserStatus.ACTIVE
    if not current:
        raise SuppressedEmail("RECIPIENT_CHANGED")


async def render(db: AsyncSession, job: EmailJob, settings: Settings) -> EmailMessage:
    action_url: str | None = settings.frontend_url + "/dashboard"
    action_label = "View in VMIS"
    if job.recipient_user_id:
        _require_current_account(await db.get(User, job.recipient_user_id), job)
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
    elif job.template_name == "REVIEW_DIGEST":
        content = await _review_digest(db, job, settings)
    elif job.template_name == "REVIEW_REMINDER":
        content = await _review_digest(db, job, settings, reminder=True)
    elif job.template_name == "ACCOUNT_NOTICE":
        notice = AccountNoticeContext.model_validate(job.context)
        content = account_notice_email(notice.notice, notice.occurred_at)
    elif job.template_name == "DECISION_DIGEST":
        content = await _decision_digest(db, job, settings)
    elif job.template_name == "EVENT_UPDATE":
        content = await _event_update(db, job, settings)
    elif job.template_name == "EVENT_REMINDER":
        content = await _event_reminder(db, job, settings)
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
        await _require_current_event(db, job, notification)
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
    if settings.email_reply_to_address:
        message["Reply-To"] = str(settings.email_reply_to_address)
    # Stops out-of-office replies. Bounces are still wanted, so do not use "All".
    message["Auto-Submitted"] = "auto-generated"
    message["X-Auto-Response-Suppress"] = "OOF, AutoReply"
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
