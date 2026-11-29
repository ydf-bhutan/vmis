import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.integrations.email.base import EmailDeliveryError
from app.modules.emails import repositories
from app.modules.emails.models import EmailJob, EmailSendReservation
from app.modules.emails.schemas import EmailEnqueue
from app.modules.emails.services import EmailService
from app.modules.emails.services.dispatch import dispatch_batch
from app.modules.emails.services.quota import reserve
from app.modules.emails.services.worker import EmailWorker
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.onboarding.services.email_verification import token_for
from app.modules.users.models import User
from tests.support import onboarding as flows
from tests.support.email import FakeMail, enqueue


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_enqueue_is_idempotent_and_owned_by_caller_transaction(mail):
    w = mail
    identifier = await enqueue(w)
    assert await enqueue(w) == identifier
    assert await w["db"].scalar(select(func.count()).select_from(EmailJob)) == 1
    with pytest.raises(ValueError, match="different email"):
        await EmailService(w["db"]).enqueue(
            EmailEnqueue(
                recipient_email="different@example.com",
                template_name="TRANSACTIONAL",
                context={"subject": "Synthetic test", "text": "<unsafe> & text"},
                idempotency_key="synthetic:test",
            )
        )
    await w["db"].rollback()
    await EmailService(w["db"]).enqueue(
        EmailEnqueue(
            recipient_email="recipient@example.com",
            template_name="TRANSACTIONAL",
            context={"subject": "Rollback", "text": "test"},
            idempotency_key="rolled-back",
        )
    )
    await w["db"].rollback()
    assert not await w["db"].scalar(
        select(EmailJob.id).where(EmailJob.idempotency_key == "rolled-back")
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_worker_sends_html_and_text_and_preserves_message_id(mail):
    w = mail
    identifier = await enqueue(w)
    sender = FakeMail()
    worker = EmailWorker(w["sessions"], w["settings"], sender)
    assert (await worker.tick())["claimed"] == 1
    assert (await w["db"].get(EmailJob, identifier)).status == "SENT"
    message = sender.messages[0]
    assert message["Message-ID"] == f"<{identifier}@example.com>"
    assert "<unsafe>" in message.get_body(preferencelist=("plain",)).get_content()
    assert "&lt;unsafe&gt;" in message.get_body(preferencelist=("html",)).get_content()
    assert (await worker.tick())["claimed"] == 0
    assert len(sender.messages) == 1


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_transient_error_backoff_then_retry(mail):
    w = mail
    identifier = await enqueue(w)
    sender = FakeMail(EmailDeliveryError("SMTP_TEMPORARY"))
    worker = EmailWorker(w["sessions"], w["settings"], sender)
    await worker.tick()
    row = await w["db"].get(EmailJob, identifier)
    assert row.status == "PENDING" and row.attempts == 1 and row.available_at > now()
    assert (await worker.tick())["claimed"] == 0
    row.available_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    sender.error = None
    await worker.tick()
    assert row.status == "SENT" and row.attempts == 2


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_auth_errors_fail_safely_pause_and_admin_retry(mail, caplog):
    w = mail
    identifier = await enqueue(w)
    worker = EmailWorker(
        w["sessions"],
        w["settings"],
        FakeMail(EmailDeliveryError("SMTP_AUTH_ERROR", False)),
    )
    await worker.tick()
    assert (await w["db"].get(EmailJob, identifier)).status == "FAILED"
    assert worker.pause_until > now()
    assert "test-only-app-password" not in caplog.text
    response = await flows.call(w, "POST", f"/admin/emails/{identifier}/retry")
    assert response["status"] == "PENDING" and response["attempts"] == 0
    await flows.call(w, "POST", f"/admin/emails/{identifier}/retry", expected=409)
    cancelled = await flows.call(w, "POST", f"/admin/emails/{identifier}/cancel")
    assert cancelled["status"] == "CANCELLED"
    await flows.call(w, "GET", "/admin/emails", as_user="volunteer", expected=403)
    rows = await flows.call(w, "GET", "/admin/emails")
    assert "context" not in rows[0] and "subject" not in rows[0]
    assert (await flows.call(w, "GET", "/admin/emails/stats"))["counts"][
        "CANCELLED"
    ] == 1


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_quota_deferral_does_not_consume_attempts(mail):
    w = mail
    w["settings"].email_rate_per_minute = 1
    assert await reserve(w["db"], w["settings"]) is None
    assert await reserve(w["db"], w["settings"]) > now()
    identifier = await enqueue(w)
    sender = FakeMail()
    worker = EmailWorker(w["sessions"], w["settings"], sender)
    await worker.tick()
    row = await w["db"].get(EmailJob, identifier)
    assert (
        row.status == "PENDING"
        and row.attempts == 0
        and row.last_error_code == "RATE_LIMITED"
    )
    assert not sender.messages
    assert worker.pause_until > now() and (await worker.tick())["claimed"] == 0
    assert (
        await w["db"].scalar(select(func.count()).select_from(EmailSendReservation))
        == 1
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_lease_recovery_and_attempt_exhaustion(mail):
    w = mail
    identifier = await enqueue(w)
    owner = uuid.uuid4()
    assert await repositories.claim(
        w["db"], count=1, owner=owner, lease_seconds=120, max_attempts=5
    ) == [identifier]
    row = await w["db"].get(EmailJob, identifier)
    row.lease_expires_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    sender = FakeMail()
    await EmailWorker(w["sessions"], w["settings"], sender).tick()
    assert row.status == "SENT" and row.attempts == 2
    second_id = await enqueue(w, "attempt-exhaustion")
    second = await w["db"].get(EmailJob, second_id)
    second.attempts = 5
    await w["db"].commit()
    await EmailWorker(w["sessions"], w["settings"], sender).tick()
    assert second.status == "FAILED" and second.last_error_code == "ATTEMPTS_EXHAUSTED"


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_verification_outbox_delivery_and_stale_challenge_suppression(mail):
    w = mail
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = None
    await w["db"].commit()
    await flows.use_verification_session(w)
    challenge = await flows.call(
        w, "POST", "/auth/email-verification/request", as_user="applicant"
    )
    sender = FakeMail()
    worker = EmailWorker(w["sessions"], w["settings"], sender)
    await worker.tick()
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "email.VERIFICATION_REQUESTED"
        )
    )
    job = await w["db"].scalar(
        select(EmailJob).where(EmailJob.workflow_event_id == event.id)
    )
    assert job.status == "SENT" and event.delivered_at is not None
    code = token_for(uuid.UUID(challenge["verification_id"]), w["settings"])
    assert code not in str(job.context)
    assert code in sender.messages[0].get_body(preferencelist=("plain",)).get_content()
    await flows.call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        {
            "verification_id": challenge["verification_id"],
            "code": code,
        },
        as_user="applicant",
    )
    data = EmailEnqueue(
        recipient_email=user.email,
        recipient_user_id=user.id,
        template_name="EMAIL_VERIFICATION",
        context=job.context,
        idempotency_key="stale-challenge",
    )
    stale = await EmailService(w["db"]).enqueue(data)
    await w["db"].commit()
    await worker.tick()
    assert stale.status == "CANCELLED" and len(sender.messages) == 1


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_review_mail_fanout_and_revalidation(mail):
    w = mail
    org = await flows.organization(w)
    unrelated = await flows.organization(w, "Unrelated mail school")
    await flows.approve_coordinator(w, org["id"])
    await flows.approve_coordinator(w, unrelated["id"], as_user="other_applicant")
    await flows.member(w, org["id"])
    consent = await flows.consent(w, org["id"])
    await dispatch_batch(w["db"], w["settings"])
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "volunteer_consent.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == consent["id"],
        )
    )
    jobs = list(
        await w["db"].scalars(
            select(EmailJob).where(EmailJob.workflow_event_id == event.id)
        )
    )
    recipients = {job.recipient_user_id for job in jobs}
    assert w["users"]["applicant"] in recipients
    assert w["users"]["other_applicant"] not in recipients
    # Assigned coordinator review takes precedence over system-wide admin fan-out.
    assert w["users"]["admin"] not in recipients
    await flows.call(w, "POST", f"/admin/volunteer-consents/{consent['id']}/verify", {})
    sender = FakeMail()
    worker = EmailWorker(w["sessions"], w["settings"], sender)
    for job in jobs:
        claimed = await repositories.claim(
            w["db"], count=1, owner=worker.owner, lease_seconds=120, max_attempts=5
        )
        if claimed:
            await worker.deliver(claimed[0])
    # Drain the small synthetic batch; terminal review jobs must be suppressed.
    for _ in range(30):
        if not (await worker.tick())["claimed"]:
            break
    assert all(job.status == "CANCELLED" for job in jobs)
    assert all("Guardian" not in message.as_string() for message in sender.messages)
