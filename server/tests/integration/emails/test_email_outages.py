"""Long mail outages keep every email and tell the people who can fix them."""

from datetime import timedelta

from sqlalchemy import func, select

from app.integrations.email.base import EmailDeliveryError
from app.modules.emails.models import EmailJob, EmailSenderPause, EmailSendReservation
from app.modules.emails.services.monitoring import (
    delivery_issues,
    report_delivery_issues,
)
from app.modules.emails.services.quota import sender_scope
from app.modules.emails.services.worker import EmailWorker
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.onboarding.services.common import now
from tests.support import onboarding as flows
from tests.support.email import FakeMail, enqueue

pytestmark = flows.pytestmark


async def make_due(w, row):
    pause = await w["db"].get(EmailSenderPause, sender_scope(w["settings"]))
    if pause:
        pause.retry_at = now() - timedelta(seconds=1)
    row.available_at = now() - timedelta(seconds=1)
    await w["db"].commit()


async def test_a_long_outage_uses_no_attempts_or_quota_and_then_recovers(mail):
    w = mail
    row = await w["db"].get(EmailJob, await enqueue(w))
    sender = FakeMail(EmailDeliveryError("SMTP_UNREACHABLE"))
    worker = EmailWorker(w["sessions"], w["settings"], sender)
    for _ in range(w["settings"].email_max_attempts * 2):
        await worker.tick()
        assert row.status == "PENDING" and row.attempts == 0
        assert row.last_error_code == "SMTP_UNREACHABLE"
        await make_due(w, row)
    reservations = select(func.count()).select_from(EmailSendReservation)
    assert await w["db"].scalar(reservations) == 0

    row.created_at = now() - timedelta(minutes=11)
    await w["db"].commit()
    assert await delivery_issues(w["db"], w["settings"], now()) == {"paused"}

    sender.error = None
    await worker.tick()
    assert row.status == "SENT" and len(sender.messages) == 1
    assert not await w["db"].get(EmailSenderPause, sender_scope(w["settings"]))
    assert not await delivery_issues(w["db"], w["settings"], now())


async def test_managers_are_alerted_once_per_period(mail):
    w = mail
    row = await w["db"].get(EmailJob, await enqueue(w))
    row.available_at = now() - timedelta(minutes=11)
    await w["db"].commit()
    current = now()
    for _ in range(2):
        issues = await delivery_issues(w["db"], w["settings"], current)
        assert issues == {"stalled"}
        await report_delivery_issues(w["db"], issues, current)
    messages = list(
        await w["db"].scalars(
            select(NotificationMessage).where(
                NotificationMessage.type == "EMAIL_DELIVERY_PROBLEM"
            )
        )
    )
    assert len(messages) == 1 and messages[0].channels == ["IN_APP"]
    told = set(
        await w["db"].scalars(
            select(NotificationReceipt.user_id).where(
                NotificationReceipt.message_id == messages[0].id
            )
        )
    )
    assert w["users"]["admin"] in told and w["users"]["volunteer"] not in told


async def test_normal_waiting_and_wrong_addresses_are_not_problems(mail):
    w = mail
    row = await w["db"].get(EmailJob, await enqueue(w))
    current = now()
    assert not await delivery_issues(w["db"], w["settings"], current)
    # Slow because of the sending limit, but still moving.
    row.available_at = current - timedelta(minutes=20)
    limited = await w["db"].get(EmailJob, await enqueue(w, "limited"))
    limited.last_error_code = "RATE_LIMITED"
    limited.available_at = current + timedelta(minutes=1)
    await w["db"].commit()
    assert not await delivery_issues(w["db"], w["settings"], current)
    limited.created_at = current - timedelta(hours=7)
    await w["db"].commit()
    assert await delivery_issues(w["db"], w["settings"], current) == {"limited"}

    limited.status, limited.last_error_code = "FAILED", "SMTP_RECIPIENT_REJECTED"
    row.status = "CANCELLED"
    await w["db"].commit()
    assert not await delivery_issues(w["db"], w["settings"], current)
    limited.last_error_code = "SMTP_REJECTED"
    await w["db"].commit()
    assert await delivery_issues(w["db"], w["settings"], current) == {"failed"}
