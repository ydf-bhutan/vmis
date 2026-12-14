"""Explicit, loopback-only endpoints for disposable Redis tests."""

import os
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from pydantic import SecretStr

from app.core.config import Settings, get_settings
from app.core.rate_limit_policies import Budget, PolicyID


def redis_test_url(variable: str, port: int) -> str:
    value = os.environ.get(variable)
    if not value:
        pytest.skip(f"Set {variable} to run against disposable Redis")
    url = urlsplit(value)
    if (
        url.scheme != "redis"
        or url.hostname not in {"127.0.0.1", "::1", "localhost"}
        or url.port != port
        or url.path not in {"", "/0"}
        or url.query
        or url.fragment
    ):
        pytest.fail(f"{variable} must use the isolated Redis DB 0 on port {port}")
    return value


def limiter_settings(budgets: dict[PolicyID, Budget] | None = None) -> Settings:
    return get_settings().model_copy(
        update={
            "redis_url": SecretStr(redis_test_url("TEST_RATE_LIMIT_REDIS_URL", 56379)),
            "rate_limit_hmac_key": SecretStr(uuid4().hex),
            "notification_namespace": f"test-{uuid4().hex}",
            "rate_limit_budgets": budgets or {},
            "rate_limit_timeout_ms": 250,
        }
    )
