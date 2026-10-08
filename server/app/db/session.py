from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.db.models import register_models


@lru_cache
def get_engine() -> AsyncEngine:
    return create_async_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        pool_size=get_settings().db_pool_size,
        max_overflow=get_settings().db_max_overflow,
        pool_timeout=10,
        connect_args={"timeout": 10, "command_timeout": 30},
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    register_models()
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def check_database_connection() -> None:
    """Open the pool's first connection before the API is marked ready."""
    async with get_engine().connect() as connection:
        await connection.execute(text("SELECT 1"))


async def close_database_connection() -> None:
    await get_engine().dispose()


async def get_db() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session
