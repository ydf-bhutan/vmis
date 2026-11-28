import pytest

from app.core.config import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://test:test@localhost:5432/test",
        app_env="development",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
        cors_origins=["http://localhost:3000"],
        refresh_cookie_secure=False,
    )
