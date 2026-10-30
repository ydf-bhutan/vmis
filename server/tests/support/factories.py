"""Small synthetic factories. Callers explicitly persist objects when needed."""

import uuid
from datetime import UTC, datetime

from starlette.requests import Request

from app.modules.users.models import User, UserStatus


def make_user(**overrides: object) -> User:
    values: dict[str, object] = {
        "id": uuid.uuid4(),
        "email": "person@example.com",
        "username": "test-person",
        "password_hash": "synthetic-password-hash",
        "status": UserStatus.ACTIVE,
        "email_verified_at": datetime.now(UTC),
        "auth_version": 0,
        "failed_login_attempts": 0,
        "locked_until": None,
        "password_changed_at": None,
        "deleted_at": None,
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }
    values.update(overrides)
    return User(**values)


def make_request(
    *, origin: str | None = "https://client.vmis.test", cookie: str | None = None
) -> Request:
    headers = [(b"user-agent", b"vmis-unit-test")]
    if origin is not None:
        headers.append((b"origin", origin.encode()))
    if cookie is not None:
        headers.append((b"cookie", cookie.encode()))
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/login",
            "scheme": "https",
            "server": ("api.vmis.test", 443),
            "client": ("127.0.0.1", 12345),
            "headers": headers,
            "query_string": b"",
        }
    )
