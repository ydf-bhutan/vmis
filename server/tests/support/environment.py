"""Test-only configuration. Never read developer dotenv files or inherited secrets."""

import os
import re

from pydantic import AliasChoices
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.core.config import Settings, get_settings


def validate_test_database_url(value: str) -> str:
    try:
        url = make_url(value)
    except (ArgumentError, ValueError):
        raise ValueError(
            "Invalid TEST_DATABASE_URL; supply a disposable PostgreSQL URL."
        ) from None
    if (
        url.drivername != "postgresql+asyncpg"
        or url.host not in {"localhost", "127.0.0.1", "::1", "postgres"}
        or not re.fullmatch(r"vmis_test(?:_[a-z0-9_]+)?", url.database or "")
        or url.query
    ):
        raise ValueError(
            "Use local PostgreSQL/asyncpg with database vmis_test or vmis_test_<suffix>; "
            "remote hosts and URL query overrides are forbidden."
        )
    return value


def configure_test_environment() -> None:
    target = os.environ.get("TEST_DATABASE_URL")
    if target:
        validate_test_database_url(target)
    # setdefault is insufficient: inherited application values must not survive.
    keys = set()
    for name, field in Settings.model_fields.items():
        keys.add(name.upper())
        alias = field.validation_alias
        if isinstance(alias, str):
            keys.add(alias.upper())
        elif isinstance(alias, AliasChoices):
            keys.update(
                choice.upper() for choice in alias.choices if isinstance(choice, str)
            )
    for key in list(os.environ):
        if key.upper() in keys:
            os.environ.pop(key)
    os.environ.update(
        DATABASE_URL=target
        or "postgresql+asyncpg://test:test@127.0.0.1:1/vmis_test_unit",
        JWT_SECRET_KEY="synthetic-unit-test-key-with-at-least-32-characters",
        APP_ENV="test",
        EMAIL_ENABLED="false",
        STORAGE_ENABLED="false",
        NOTIFICATIONS_WORKER_IN_APP="false",
        EMAIL_WORKER_IN_APP="false",
        READ_CACHE_ENABLED="false",
    )
    # Applies to every Settings() constructed by the tests, not only get_settings().
    Settings.model_config["env_file"] = None
    get_settings.cache_clear()
