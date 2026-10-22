import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.security import hash_password, hash_refresh_token
from app.modules.users.models import User
from tests.support.auth import PASSWORD
from tests.support.auth_security import settings  # noqa: F401 - shared pytest fixture
from tests.support.factories import make_user


@pytest_asyncio.fixture
async def auth_user(db_session: AsyncSession) -> User:
    user = make_user(password_hash=hash_password(PASSWORD))
    db_session.add(user)
    await db_session.commit()
    return user


@pytest.fixture
def account_link(
    db_session: AsyncSession,
) -> Callable[..., tuple[str, AccountActionToken]]:
    def create(user: User, *, purpose: str = "RECOVERY", **overrides):
        raw = f"synthetic-account-link-{uuid.uuid4().hex}"
        values = {
            "user_id": user.id,
            "token_hash": hash_refresh_token(raw),
            "purpose": purpose,
            "expires_at": datetime.now(UTC) + timedelta(hours=1),
        }
        values.update(overrides)
        token = AccountActionToken(**values)
        db_session.add(token)
        return raw, token

    return create
