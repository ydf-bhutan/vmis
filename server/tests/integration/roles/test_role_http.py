import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.users.models import User, UserStatus


def test_role_endpoint_rejects_unauthorized_and_forbidden() -> None:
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
    session.scalar.return_value = None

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
            assert client.get("/api/v1/roles").status_code == 401
            role_id = uuid.uuid4()
            assert client.delete(f"/api/v1/roles/{role_id}").status_code == 401
            token = create_access_token(user.id, settings)
            response = client.get(
                "/api/v1/roles", headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 403
            assert response.json() == {
                "detail": "Insufficient permissions: requires roles.read"
            }
            delete_response = client.delete(
                f"/api/v1/roles/{role_id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert delete_response.status_code == 403
            assert delete_response.json() == {
                "detail": "Insufficient permissions: requires roles.delete"
            }
    finally:
        app.dependency_overrides.clear()
