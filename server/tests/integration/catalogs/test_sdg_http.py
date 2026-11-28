import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.users.models import User, UserStatus


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/api/v1/sdgs", None),
        ("GET", f"/api/v1/sdgs/{uuid.uuid4()}", None),
        ("POST", "/api/v1/sdgs", {"name": "New SDG"}),
        ("PUT", f"/api/v1/sdgs/{uuid.uuid4()}", {"name": "Updated SDG"}),
        ("PATCH", f"/api/v1/sdgs/{uuid.uuid4()}/status", {"is_active": False}),
        ("DELETE", f"/api/v1/sdgs/{uuid.uuid4()}", None),
    ],
)
def test_sdg_endpoints_require_permissions(
    method: str, path: str, body: dict | None
) -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
    )
    user = User(
        id=uuid.uuid4(),
        email="user@example.com",
        username="user",
        password_hash="unused",
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
    )
    session = AsyncMock()
    session.get.return_value = user

    class EmptyScalars:
        def all(self) -> list[str]:
            return []

    session.scalars.return_value = EmptyScalars()

    async def fake_db():
        yield session

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with TestClient(app) as client:
            assert client.request(method, path, json=body).status_code == 401
            token = create_access_token(user.id, settings)
            headers = {"Authorization": f"Bearer {token}"}
            assert (
                client.request(method, path, json=body, headers=headers).status_code
                == 403
            )
    finally:
        app.dependency_overrides.clear()
