"""Sending yourself a test, failed emails in plain words, and the reply address."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.integrations.email.base import EmailDeliveryError
from app.main import app
from app.modules.audit.models import AuditOutbox
from app.modules.emails.models import EmailJob, EmailSettings
from app.modules.emails.services.settings import (
    effective_email_settings,
    options_from_base,
)
from app.modules.emails.services.worker import EmailWorker
from app.modules.onboarding.services.common import now
from app.modules.users.models import User, UserProfile
from tests.support import onboarding as flows
from tests.support.email import FakeMail

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not flows.file_tests.geography_tests.TEST_URL,
        reason="Requires migrated disposable PostgreSQL",
    ),
]
TEST = "/admin/email-settings/test"


@pytest.fixture
def live(mail, monkeypatch):
    """The API sees the same enabled sender as the worker."""
    monkeypatch.setitem(
        app.dependency_overrides, get_settings, lambda: mail["settings"]
    )
    return mail


async def deliver(w, transport=None):
    transport = transport or FakeMail()
    await EmailWorker(w["sessions"], w["settings"], transport).tick()
    w["db"].expire_all()
    return transport


async def test_a_test_email_goes_only_to_the_person_who_asked(live):
    w = live
    await flows.call(w, "POST", TEST, as_user="volunteer", expected=403)
    admin = await w["db"].get(User, w["users"]["admin"])
    address = admin.email
    # A chosen recipient is not part of the request, so it changes nothing.
    sent = await flows.call(
        w, "POST", TEST, {"recipient_email": "other@example.com"}, expected=202
    )
    assert (sent["status"], sent["recipient_email"]) == ("PENDING", address)

    transport = await deliver(w)
    messages = [m for m in transport.messages if m["Subject"] == "VMIS test email"]
    assert [m["To"] for m in messages] == [address]
    assert messages[0]["Reply-To"] == "info@bhutanyouth.org"
    result = await flows.call(w, "GET", f"{TEST}/{sent['id']}")
    assert (result["status"], result["problem"]) == ("SENT", None)

    staged = [
        row.payload
        for row in await w["db"].scalars(select(AuditOutbox))
        if row.payload["action"] == "TEST_REQUESTED"
    ]
    assert len(staged) == 1 and address not in str(staged[0]["changes"])


async def test_test_emails_are_limited_and_private(live):
    w = live
    sent = await flows.call(w, "POST", TEST, expected=202)
    again = await flows.call(w, "POST", TEST, expected=429)
    assert "less than a minute ago" in again["detail"]
    job = await w["db"].get(EmailJob, uuid.UUID(sent["id"]))
    job.created_at = now() - timedelta(seconds=61)
    job.idempotency_key = f"test-email:{w['users']['admin']}:0"
    await w["db"].commit()
    await flows.call(w, "POST", TEST, expected=202)

    # Someone else's test, or any other email, cannot be looked up here.
    job.recipient_user_id = w["users"]["volunteer"]
    await w["db"].commit()
    await flows.call(w, "GET", f"{TEST}/{sent['id']}", expected=404)
    job.recipient_user_id = w["users"]["admin"]
    job.idempotency_key = "review-digest:synthetic"
    await w["db"].commit()
    await flows.call(w, "GET", f"{TEST}/{sent['id']}", expected=404)


async def test_a_test_email_explains_a_sender_problem(live):
    w = live
    sent = await flows.call(w, "POST", TEST, expected=202)
    await deliver(w, FakeMail(EmailDeliveryError("SMTP_AUTH_ERROR", False)))
    result = await flows.call(w, "GET", f"{TEST}/{sent['id']}")
    assert result["status"] == "PENDING"
    assert "did not accept the VMIS username or password" in result["problem"]
    quota = await flows.call(w, "GET", "/admin/email-settings/quota")
    assert quota["pause"]["problem"] == result["problem"]


async def test_no_test_email_is_queued_while_email_is_off(live):
    w = live
    w["settings"] = w["settings"].model_copy(update={"email_enabled": False})
    refused = await flows.call(w, "POST", TEST, expected=409)
    assert "turned off" in refused["detail"]
    assert not await w["db"].scalar(
        select(EmailJob.id).where(EmailJob.idempotency_key.startswith("test-email:"))
    )


async def test_failed_emails_name_the_person_and_problem(live):
    w = live
    volunteer = await w["db"].get(User, w["users"]["volunteer"])
    profile = await w["db"].get(UserProfile, volunteer.id)
    assert profile is not None
    profile.first_name, profile.last_name = "Karma", "Dorji"
    name = "Karma Dorji"
    common = {"status": "FAILED", "context": {"subject": "Private", "text": "Private"}}
    known = EmailJob(
        idempotency_key="failed:known",
        recipient_email=volunteer.email,
        recipient_user_id=volunteer.id,
        template_name="EVENT_REMINDER",
        last_error_code="SMTP_RECIPIENT_REJECTED",
        **common,
    )
    unknown = EmailJob(
        idempotency_key="failed:unknown",
        recipient_email="gone@example.com",
        template_name="TRANSACTIONAL",
        last_error_code=None,
        **common,
    )
    w["db"].add_all([known, unknown])
    await w["db"].commit()
    rows = {
        row["recipient_email"]: row
        for row in await flows.call(w, "GET", "/admin/emails?status=FAILED")
    }
    first = rows[volunteer.email]
    assert (first["recipient_name"], first["description"]) == (name, "Event reminder")
    assert "did not accept this person's address" in first["problem"]
    assert rows["gone@example.com"]["recipient_name"] is None
    assert rows["gone@example.com"]["problem"] == "The email could not be sent."
    assert "Private" not in str(rows)

    retried = await flows.call(w, "POST", f"/admin/emails/{first['id']}/retry")
    assert (retried["status"], retried["problem"]) == ("PENDING", None)
    assert retried["recipient_name"] == name


async def test_settings_saved_before_the_reply_address_still_work(live):
    w = live
    options = options_from_base(w["settings"]).model_dump(mode="json")
    del options["email_reply_to_address"]
    w["db"].add(EmailSettings(id=1, version=1, options=options))
    await w["db"].commit()
    effective = await effective_email_settings(w["db"], w["settings"])
    assert effective.email_enabled
    assert effective.email_reply_to_address == "info@bhutanyouth.org"

    path = "/admin/email-settings"
    current = await flows.call(w, "GET", path)
    assert current["email_reply_to_address"] == "info@bhutanyouth.org"
    draft = {
        key: value
        for key, value in current.items()
        if key.startswith("email_") or key in {"version", "notification_max_inflight"}
    }
    await flows.call(
        w, "PUT", path, {**draft, "email_reply_to_address": "nobody"}, expected=422
    )
    saved = await flows.call(w, "PUT", path, {**draft, "email_reply_to_address": None})
    # A cleared address stays cleared instead of returning to the default.
    assert saved["email_reply_to_address"] is None
    effective = await effective_email_settings(w["db"], w["settings"])
    assert effective.email_reply_to_address is None
