from email.message import EmailMessage

import pytest
from aiosmtplib.errors import (
    SMTPConnectResponseError,
    SMTPDataError,
    SMTPSenderRefused,
    SMTPServerDisconnected,
)

from app.integrations.email.base import EmailDeliveryError
from app.integrations.email.smtp import SMTPTransport
from tests.support.email import config


@pytest.mark.asyncio
async def test_gmail_starttls_is_mandatory_and_auth_error_sanitized(monkeypatch):
    from aiosmtplib.errors import SMTPAuthenticationError

    parameters = []

    class RejectedSMTP:
        is_connected = False

        def __init__(self, **kwargs):
            parameters.append(kwargs)

        async def connect(self):
            raise SMTPAuthenticationError(
                535, "synthetic-password and recipient@example.com"
            )

        def close(self):
            pass

    monkeypatch.setattr("app.integrations.email.smtp.SMTP", RejectedSMTP)
    settings = config(
        email_enabled=True,
        email_smtp_username="sender@gmail.com",
        email_smtp_password="synthetic-password",
        email_from_address="sender@gmail.com",
    )
    sender = SMTPTransport(settings)
    try:
        with pytest.raises(EmailDeliveryError) as caught:
            await sender.send(EmailMessage())
        assert caught.value.code == "SMTP_AUTH_ERROR" and not caught.value.retryable
        assert "synthetic-password" not in str(caught.value)
        assert parameters[0]["start_tls"] is True
        assert parameters[0]["use_tls"] is False
        assert parameters[0]["validate_certs"] is True
    finally:
        await sender.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "connect_error,send_error,code,retryable",
    [
        (OSError("down"), None, "SMTP_UNREACHABLE", True),
        (SMTPConnectResponseError(554, "no"), None, "SMTP_UNREACHABLE", True),
        (None, SMTPServerDisconnected("gone"), "SMTP_UNAVAILABLE", True),
        (None, SMTPSenderRefused(550, "no", "a@b.c"), "SMTP_SENDER_REJECTED", False),
        (None, SMTPSenderRefused(552, "big", "a@b.c"), "SMTP_REJECTED", False),
        (None, SMTPDataError(451, "later"), "SMTP_TEMPORARY", True),
        (None, SMTPDataError(554, "spam"), "SMTP_REJECTED", False),
    ],
)
async def test_outages_are_told_apart_from_one_bad_message(
    monkeypatch, connect_error, send_error, code, retryable
):
    class FailingSMTP:
        is_connected = False

        def __init__(self, **kwargs):
            pass

        async def connect(self):
            if connect_error:
                raise connect_error

        async def send_message(self, message):
            raise send_error

        def close(self):
            pass

    monkeypatch.setattr("app.integrations.email.smtp.SMTP", FailingSMTP)
    sender = SMTPTransport(config(email_smtp_host="smtp.example.org"))
    with pytest.raises(EmailDeliveryError) as caught:
        await sender.send(EmailMessage())
    assert (caught.value.code, caught.value.retryable) == (code, retryable)
    await sender.close()
