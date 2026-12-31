import uuid
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import func, select

from app.core.config import get_settings
from app.integrations.email.base import EmailDeliveryError
from app.main import app
from app.modules.emails.models import (
    EmailJob,
    EmailSenderPause,
    EmailSendReservation,
    EmailSettings,
)
from app.modules.emails.repositories import jobs as repositories
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services import EmailService
from app.modules.emails.services.dispatch import dispatch_batch
from app.modules.emails.services.quota import reserve, sender_scope
from app.modules.emails.services.settings import effective_email_settings
from app.modules.emails.services.worker import EmailWorker
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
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
async def test_email_settings_are_permissioned_versioned_and_encrypted(
    mail, monkeypatch
):
    w = mail
    base = w["settings"].model_copy(
        update={
            "email_settings_encryption_keys": SecretStr(Fernet.generate_key().decode())
        }
    )
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: base)
    path = "/admin/email-settings"
    await flows.call(w, "GET", path, as_user="volunteer", expected=403)
    await flows.call(w, "GET", f"{path}/quota", as_user="volunteer", expected=403)
    current = await flows.call(w, "GET", path)
    draft = {
        key: value
        for key, value in current.items()
        if key.startswith("email_") or key in {"version", "notification_max_inflight"}
    }
    password = "synthetic-new-smtp-secret"
    draft.update(
        email_smtp_username="updated@example.com",
        email_from_address="updated@example.com",
        smtp_password=password,
    )
    changed = await flows.call(w, "PUT", path, draft)
    assert changed["source"] == "saved" and changed["password_source"] == "saved"
    assert password not in str(changed)
    stored = await w["db"].get(EmailSettings, 1)
    assert (
        stored is not None
        and stored.smtp_password
        and password.encode() not in stored.smtp_password
    )
    effective = await effective_email_settings(w["db"], base)
    assert effective.email_from_address == "updated@example.com"
    assert (
        effective.email_smtp_password
        and effective.email_smtp_password.get_secret_value() == password
    )
    await flows.call(w, "PUT", path, draft, expected=409)
    await flows.call(
        w,
        "PUT",
        path,
        {**draft, "version": changed["version"], "email_smtp_host": "localhost"},
        expected=422,
    )
    quota = await flows.call(w, "GET", f"{path}/quota")
    assert quota["windows"][1]["limit"] == effective.email_daily_limit
    restored = await flows.call(
        w, "POST", f"{path}/reset", {"version": changed["version"]}
    )
    assert (
        restored["source"] == "environment"
        and restored["email_from_address"] == base.email_from_address
    )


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
async def test_auth_errors_pause_sender_across_workers_and_preserve_jobs(mail, caplog):
    w = mail
    identifier = await enqueue(w)
    worker = EmailWorker(
        w["sessions"],
        w["settings"],
        FakeMail(EmailDeliveryError("SMTP_AUTH_ERROR", False)),
    )
    await worker.tick()
    row = await w["db"].get(EmailJob, identifier)
    assert row.status == "PENDING" and row.attempts == 0
    pause = await w["db"].get(EmailSenderPause, sender_scope(w["settings"]))
    assert pause is not None and pause.retry_at > now()
    second = await enqueue(w, "smtp-pause:second")
    healthy_transport = FakeMail()
    another = EmailWorker(w["sessions"], w["settings"], healthy_transport)
    await another.tick()
    assert not healthy_transport.messages
    assert (await w["db"].get(EmailJob, second)).attempts == 0
    assert "test-only-app-password" not in caplog.text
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
    assert row.available_at > now() and (await worker.tick())["claimed"] == 0
    assert (
        await w["db"].scalar(select(func.count()).select_from(EmailSendReservation))
        == 1
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_regular_backlog_cannot_spend_reserved_quota(mail):
    w = mail
    settings = w["settings"].model_copy(
        update={
            "email_rate_per_minute": 3,
            "email_critical_rate_reserve": 1,
            "email_daily_limit": 3,
            "email_critical_daily_reserve": 1,
        }
    )
    assert await reserve(w["db"], settings) is None
    assert await reserve(w["db"], settings) is None
    assert await reserve(w["db"], settings) > now()
    assert await reserve(w["db"], settings, critical=True) is None
    assert await reserve(w["db"], settings, critical=True) > now()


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
    second.attempts = w["settings"].email_max_attempts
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
    jobs = [
        job
        for job in await w["db"].scalars(
            select(EmailJob).where(EmailJob.template_name == "REVIEW_DIGEST")
        )
        if job.context["event_ids"] == [str(event.id)]
    ]
    recipients = {job.recipient_user_id for job in jobs}
    assert w["users"]["applicant"] in recipients
    assert w["users"]["other_applicant"] not in recipients
    assert w["users"]["admin"] not in recipients
    await flows.call(
        w,
        "POST",
        f"/admin/volunteer-consents/{consent['id']}/verify",
        {},
        as_user="applicant",
    )
    for job in jobs:
        job.available_at = datetime.now(UTC) - timedelta(seconds=1)
    await w["db"].commit()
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


async def digest_for(w, user):
    return list(
        await w["db"].scalars(
            select(EmailJob).where(
                EmailJob.template_name == "REVIEW_DIGEST",
                EmailJob.recipient_user_id == w["users"][user],
            )
        )
    )


async def drain(w, sender):
    worker = EmailWorker(w["sessions"], w["settings"], sender)
    for _ in range(30):
        if not (await worker.tick())["claimed"]:
            return
    raise AssertionError("Email queue did not drain")


async def joined_volunteer(w):
    """One coordinator, plus a volunteer whose affiliation and consent need review."""
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await dispatch_batch(w["db"], w["settings"])
    await drain(w, FakeMail())
    membership = await flows.member(w, org["id"], approve=False)
    await dispatch_batch(w["db"], w["settings"])
    consent = await flows.consent(w, org["id"])
    await dispatch_batch(w["db"], w["settings"])
    return membership, consent


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_review_requests_wait_and_share_one_email(mail):
    w = mail
    await joined_volunteer(w)
    waiting = [job for job in await digest_for(w, "applicant") if job.sent_at is None]
    assert len(waiting) == 1
    job = waiting[0]
    assert len(job.context["event_ids"]) == 2
    assert job.available_at > datetime.now(UTC) + timedelta(minutes=9)

    sender = FakeMail()
    await drain(w, sender)
    assert not sender.messages, "nothing is sent before the wait ends"

    job.available_at = datetime.now(UTC) - timedelta(seconds=1)
    await w["db"].commit()
    await drain(w, sender)
    assert job.status == "SENT"
    assert [m["Subject"] for m in sender.messages] == ["You have 2 items to review"]
    text = sender.messages[0].get_body(preferencelist=("plain",)).get_content()
    assert "/dashboard/organization-memberships/" in text
    assert "/dashboard/volunteer-consents" in text


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_items_decided_during_the_wait_are_left_out(mail):
    w = mail
    _, consent = await joined_volunteer(w)
    await flows.call(
        w,
        "POST",
        f"/admin/volunteer-consents/{consent['id']}/verify",
        {},
        as_user="applicant",
    )
    job = next(job for job in await digest_for(w, "applicant") if job.sent_at is None)
    job.available_at = datetime.now(UTC) - timedelta(seconds=1)
    await w["db"].commit()
    sender = FakeMail()
    await drain(w, sender)
    reviewer = [m for m in sender.messages if m["To"] == job.recipient_email]
    assert [m["Subject"] for m in reviewer] == [
        "An Organization / Institution affiliation needs your review"
    ]


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_submission_receipts_are_in_app_only_and_decisions_are_emailed(mail):
    w = mail
    _, consent = await joined_volunteer(w)
    await flows.call(
        w,
        "POST",
        f"/admin/volunteer-consents/{consent['id']}/verify",
        {},
        as_user="applicant",
    )
    await dispatch_batch(w["db"], w["settings"])
    emailed = {
        event_id
        for context in await w["db"].scalars(
            select(EmailJob.context).where(EmailJob.template_name == "DECISION_DIGEST")
        )
        for event_id in context["event_ids"]
    }
    rows = (
        await w["db"].execute(
            select(NotificationMessage, NotificationReceipt.read_at)
            .join(NotificationReceipt)
            .where(NotificationReceipt.in_app.is_(True))
            .execution_options(populate_existing=True)
        )
    ).all()
    found = {message.type: (message, read_at) for message, read_at in rows}
    receipt, _ = found["volunteer_consent.SUBMITTED"]
    decision, _ = found["volunteer_consent.VERIFIED"]
    assert str(receipt.workflow_event_id) not in emailed
    assert str(decision.workflow_event_id) in emailed
    review, read_at = found["volunteer_consent.REVIEW_REQUIRED"]
    assert " submitted a consent submission." in review.body
    # Deciding clears the request for every reviewer, but not other requests.
    assert read_at is not None
    assert found["organization_membership.REVIEW_REQUIRED"][1] is None


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_decisions_made_together_share_one_email(mail):
    w = mail
    membership, consent = await joined_volunteer(w)
    for path, body in (
        (
            f"/coordinator/organization-memberships/{membership['id']}/approve",
            {"version": membership["version"]},
        ),
        (f"/admin/volunteer-consents/{consent['id']}/verify", {}),
    ):
        await flows.call(w, "POST", path, body, as_user="applicant")
        await dispatch_batch(w["db"], w["settings"])
    [job] = await w["db"].scalars(
        select(EmailJob).where(
            EmailJob.template_name == "DECISION_DIGEST",
            EmailJob.recipient_user_id == w["users"]["volunteer"],
        )
    )
    assert len(job.context["event_ids"]) == 2 and job.priority == 0
    job.available_at = datetime.now(UTC) - timedelta(seconds=1)
    await w["db"].commit()
    sender = FakeMail()
    await drain(w, sender)
    [message] = [m for m in sender.messages if m["To"] == job.recipient_email]
    assert message["Subject"] == "You have 2 updates on your submissions"
    text = message.get_body(preferencelist=("plain",)).get_content()
    assert "affiliation is approved" in text and "is verified" in text


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_outcomes_nobody_decided_stay_in_app(mail):
    w = mail
    volunteer = w["users"]["volunteer"]
    outcomes = [
        ("coordinator_application.CANCELLED", {}, False),
        ("portfolio_record.PUBLISHED", {}, False),
        ("organization_membership.APPROVED", {"automatic": True}, False),
        ("organization_membership.APPROVED", {"automatic": False}, True),
        ("organization_membership.REJECTED", {}, True),
    ]
    events = [
        WorkflowEvent(
            topic=topic,
            recipient_user_id=volunteer,
            payload={"entity_id": str(uuid.uuid4()), **extra},
        )
        for topic, extra, _ in outcomes
    ]
    w["db"].add_all(events)
    await w["db"].commit()
    await dispatch_batch(w["db"], w["settings"])
    told = set(
        await w["db"].scalars(
            select(NotificationMessage.workflow_event_id)
            .join(NotificationReceipt)
            .where(NotificationReceipt.user_id == volunteer)
        )
    )
    assert told == {event.id for event in events}
    [job] = await w["db"].scalars(
        select(EmailJob).where(EmailJob.recipient_user_id == volunteer)
    )
    assert set(job.context["event_ids"]) == {
        str(event.id)
        for event, (_, _, emailed) in zip(events, outcomes, strict=True)
        if emailed
    }
