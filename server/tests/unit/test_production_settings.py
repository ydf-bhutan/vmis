import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings

PRODUCTION = {
    "app_env": "production",
    "frontend_url": "https://volunteer.example.org",
    "cors_origins": ["https://volunteer.example.org"],
    "email_enabled": True,
    "email_smtp_username": "vmis@example.org",
    "email_smtp_password": "synthetic-smtp-password",
    "email_from_address": "vmis@example.org",
    "notifications_worker_in_app": False,
}


def production_settings(**overrides):
    return Settings.model_validate(
        {**get_settings().model_dump(), **PRODUCTION, **overrides}
    )


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"refresh_cookie_secure": False}, "secure authentication cookies"),
        ({"frontend_url": "http://volunteer.example.org"}, "HTTPS origin"),
        ({"cors_origins": ["https://localhost"]}, "include FRONTEND_URL"),
        ({"cors_origins": ["*"]}, "include FRONTEND_URL"),
        ({"email_enabled": False}, "account verification"),
        ({"notifications_worker_in_app": True}, "standalone notification workers"),
    ],
)
def test_production_rejects_incomplete_release_configuration(overrides, message):
    with pytest.raises(ValidationError, match=message):
        production_settings(**overrides)


def test_https_deployment_settings_are_accepted():
    settings = production_settings()
    assert settings.frontend_url in settings.cors_origins
    assert settings.refresh_cookie_secure
