import uuid
from contextlib import asynccontextmanager
from datetime import timedelta

import pytest
import pytest_asyncio
import test_onboarding_integration as flows
from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select

from app.core.config import Settings
from app.integrations.email.base import EmailDeliveryError
from app.modules.emails import repositories
from app.modules.emails.models import EmailJob, EmailSendReservation
from app.modules.emails.schemas import EmailEnqueue, TransactionalContent
from app.modules.emails.services import EmailService
from app.modules.emails.services.dispatch import dispatch_batch
from app.modules.emails.services.quota import reserve
from app.modules.emails.services.worker import EmailWorker
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.users.models import User
from app.seeders.email_permissions import EMAIL_PERMISSIONS

api = flows.api
files_api = flows.files_api
workflow = flows.workflow


class FakeMail:
    def __init__(self, error=None):
        self.messages = []
        self.error = error
        self.closed = False

    async def send(self, message):
        if self.error:
            raise self.error
        self.messages.append(message)

    async def close(self):
        self.closed = True


@pytest_asyncio.fixture
async def mail(workflow):
    w = workflow
    w["settings"] = w["settings"].model_copy(
        update={
            "email_enabled": True,
            "email_smtp_username": "synthetic-sender@example.com",
            "email_from_address": "synthetic-sender@example.com",
            "email_smtp_password": SecretStr("test-only-app-password"),
            "email_worker_concurrency": 1,
        }
    )

    @asynccontextmanager
    async def sessions():
        yield w["db"]

    w["sessions"] = sessions
    for code in EMAIL_PERMISSIONS:
        perm = await w["db"].scalar(select(Permission).where(Permission.code == code))
        role = await w["db"].scalar(
            select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
        )
        w["db"].add(RolePermission(role_id=role.id, permission_id=perm.id))
    await w["db"].commit()
    return w


def config(**kwargs):
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
        **kwargs,
    )


@pytest.mark.parametrize(
    "values",
    [
        {"email_enabled": True},
        {"email_smtp_port": 465},
        {"email_smtp_port": 587, "email_smtp_security": "TLS"},
        {"email_smtp_security": "NONE"},
        {"email_from_name": "VMIS\r\nBcc: victim@example.com"},
        {"email_job_lease_seconds": 30},
    ],
)
def test_unsafe_or_incomplete_email_configuration_rejected(values):
    with pytest.raises(ValidationError):
        config(**values)


def test_google_tls_presets_and_secret_redaction():
    settings = config(
        email_enabled=True,
        email_smtp_port=465,
        email_smtp_security="TLS",
        email_smtp_username="sender@gmail.com",
        email_from_address="sender@gmail.com",
        email_smtp_password="private-app-password",
    )
    assert "private-app-password" not in repr(settings)
    assert "private-app-password" not in settings.model_dump_json()
    with pytest.raises(ValidationError):
        TransactionalContent(subject="Hello\nBcc: victim@example.com", text="test")


async def enqueue(w, key="synthetic:test"):
    row = await EmailService(w["db"]).enqueue(
        EmailEnqueue(
            recipient_email="recipient@example.com",
            template_name="TRANSACTIONAL",
            context={"subject": "Synthetic test", "text": "<unsafe> & text"},
            idempotency_key=key,
        )
    )
    await w["db"].commit()
    return row.id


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
    assert challenge["development_token"] not in str(job.context)
    assert (
        challenge["development_token"]
        in sender.messages[0].get_body(preferencelist=("plain",)).get_content()
    )
    await flows.call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        {
            "verification_id": challenge["verification_id"],
            "token": challenge["development_token"],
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
    assert w["users"]["admin"] in recipients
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
