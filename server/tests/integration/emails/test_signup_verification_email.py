"""The first verification code is emailed as soon as a new account signs in."""

import uuid

import pytest

from app.modules.emails.services.worker import EmailWorker
from app.modules.onboarding.services.email_verification import token_for
from tests.support import onboarding as flows
from tests.support.email import FakeMail


@pytest.mark.asyncio
@pytest.mark.skipif(
    not flows.file_tests.geography_tests.TEST_URL,
    reason="Requires migrated disposable PostgreSQL",
)
async def test_first_code_is_emailed_without_a_resend(mail):
    w = mail
    client = w["client"]
    credentials = {
        "email": f"first-{uuid.uuid4().hex}@example.com",
        "password": "first-code-password-123",
    }
    created = await client.post(
        "/api/v1/auth/register", json={**credentials, "first_name": "First"}
    )
    assert created.status_code == 201
    login = await client.post("/api/v1/auth/login", json=credentials)
    assert login.json()["detail"]["code"] == "EMAIL_VERIFICATION_REQUIRED"
    session = await client.post(
        "/api/v1/auth/email-verification/session", json=credentials
    )
    challenge = session.json()["data"]["challenge"]

    sender = FakeMail()
    await EmailWorker(w["sessions"], w["settings"], sender).tick()

    code = token_for(uuid.UUID(challenge["verification_id"]), w["settings"])
    assert [message["To"] for message in sender.messages] == [credentials["email"]]
    body = sender.messages[0].get_body(preferencelist=("plain",)).get_content()
    assert code in body
