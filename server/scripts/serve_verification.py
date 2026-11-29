"""Run a loopback-only API with synthetic settings and a guarded test database.

Run from server/: uv run python -m scripts.serve_verification
Migrate TEST_DATABASE_URL first. Never use this entry point for deployment.
"""

import asyncio
import os

import uvicorn
from sqlalchemy import select

from tests.support.environment import configure_test_environment


async def prepare() -> None:
    from app.db.session import get_engine, get_session_factory
    from app.modules.auth.services.security import hash_password
    from app.modules.roles.repositories.roles import assign_account_role
    from app.modules.users.models import User
    from app.seeders.seed_rbac import seed_catalog
    from tests.support.auth import PASSWORD
    from tests.support.factories import make_user

    async with get_session_factory()() as session:
        roles = await seed_catalog(session)
        user = await session.scalar(
            select(User).where(User.email == "browser@example.com")
        )
        if user is None:
            user = make_user(
                email="browser@example.com",
                username="browser-verification",
                password_hash=hash_password(PASSWORD),
            )
            session.add(user)
            await session.flush()
            await assign_account_role(session, user.id, roles["USER"])
        await session.commit()
    await get_engine().dispose()


if __name__ == "__main__":
    if not os.environ.get("TEST_DATABASE_URL"):
        raise SystemExit("Set an explicit disposable TEST_DATABASE_URL first")
    configure_test_environment()
    os.environ.update(
        FRONTEND_URL="http://127.0.0.1:53000",
        CORS_ORIGINS='["http://127.0.0.1:53000"]',
        REFRESH_COOKIE_SECURE="false",
        NOTIFICATIONS_ENABLED="false",
    )
    asyncio.run(prepare())
    uvicorn.run("app.main:app", host="127.0.0.1", port=58000, access_log=False)
