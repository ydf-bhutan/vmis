import uuid
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.users.models import User, UserStatus


def test_resource_endpoints_require_permissions() -> None:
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
            assert client.get("/api/v1/volunteer-terms").status_code == 401
            assert client.get("/api/v1/resource-categories").status_code == 401
            assert (
                client.delete(f"/api/v1/volunteer-terms/{uuid.uuid4()}").status_code
                == 401
            )
            assert (
                client.delete(f"/api/v1/resource-categories/{uuid.uuid4()}").status_code
                == 401
            )
            token = create_access_token(user.id, settings)
            headers = {"Authorization": f"Bearer {token}"}
            assert (
                client.get("/api/v1/volunteer-terms", headers=headers).status_code
                == 403
            )
            assert (
                client.get("/api/v1/resource-categories", headers=headers).status_code
                == 403
            )
            assert (
                client.delete(
                    f"/api/v1/volunteer-terms/{uuid.uuid4()}", headers=headers
                ).status_code
                == 403
            )
            assert (
                client.delete(
                    f"/api/v1/resource-categories/{uuid.uuid4()}", headers=headers
                ).status_code
                == 403
            )
    finally:
        app.dependency_overrides.clear()
