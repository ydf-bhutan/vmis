import pytest
from pydantic import ValidationError

from app.modules.emails.schemas.context import TransactionalContent
from tests.support.email import config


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
