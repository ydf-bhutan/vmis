from app.core.config import Settings


def config(**kwargs):
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
        **kwargs,
    )
