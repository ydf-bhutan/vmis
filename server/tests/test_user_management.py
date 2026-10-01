import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.schemas import (
    AccessLinkRead,
    ManagedUserCreate,
    UserStatusUpdate,
)
from app.modules.users.services.management import (
    create_user,
    get_user,
    managed_user_read,
    resend_account_link,
    set_user_status,
)


def user_form(role_id: uuid.UUID, **overrides: object) -> ManagedUserCreate:
    values: dict[str, object] = {
        "email": "new@example.com",
        "contact_no": "+975 17123456",
        "date_of_birth": "2000-01-01",
        "gender": "FEMALE",
        "marital_status": "SINGLE",
        "country": "Bhutan",
        "volunteer_term": "2026",
        "dzongkhag": "Thimphu",
        "gewog": "Chang",
        "village": "Changzamtok",
        "role_id": role_id,
    }
    values.update(overrides)
    return ManagedUserCreate.model_validate(values)


def managed_user(status: UserStatus = UserStatus.ACTIVE) -> User:
    now = datetime.now(UTC)
    role = Role(
        id=uuid.uuid4(),
        code="COORDINATOR",
        name="Coordinator",
        is_system_role=True,
        is_active=True,
    )
    user = User(
        id=uuid.uuid4(),
        email="person@example.com",
        username="person",
        password_hash="unused",
        status=status,
        created_at=now,
        updated_at=now,
    )
    user.profile = UserProfile(first_name="Test", last_name="Person")
    user.roles = [UserRole(user_id=user.id, role_id=role.id, role=role)]
    return user


def test_managed_user_allows_profiles_without_names() -> None:
    user = managed_user()
    user.profile.first_name = None
    user.profile.last_name = None

    result = managed_user_read(user)

    assert result.first_name is None
    assert result.last_name is None


@pytest.mark.asyncio
async def test_create_user_sends_invitation(monkeypatch: pytest.MonkeyPatch) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="COORDINATOR",
        name="Coordinator",
        is_system_role=True,
        is_active=True,
    )
    current = managed_user()
    session = AsyncMock()
    captured: list[User] = []
    session.add = captured.append

    async def flush() -> None:
        if captured:
            now = datetime.now(UTC)
            captured[0].id = uuid.uuid4()
            captured[0].created_at = now
            captured[0].updated_at = now

    session.flush.side_effect = flush
    monkeypatch.setattr(
        "app.modules.users.services.management.find_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.get_role", AsyncMock(return_value=role)
    )
    issue = AsyncMock(
        return_value=AccessLinkRead(purpose="INVITATION", sent_to="new@example.com")
    )
    monkeypatch.setattr(
        "app.modules.users.services.management._issue_account_link", issue
    )
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
    )

    result = await create_user(
        session,
        user_form(role.id, username="new-user", first_name="New", last_name="User"),
        current,
        settings,
    )

    assert result.status == UserStatus.PENDING
    assert result.roles[0].code == "COORDINATOR"
    assert result.contact_no == "+975 17123456"
    assert result.dzongkhag == "Thimphu"
    issue.assert_awaited_once()
    session.commit.assert_awaited_once()


def test_account_active_switch_resolves_to_status() -> None:
    assert UserStatusUpdate(account_active=True).resolved_status == UserStatus.ACTIVE
    assert (
        UserStatusUpdate(account_active=False).resolved_status == UserStatus.DEACTIVATED
    )


@pytest.mark.asyncio
async def test_create_user_rejects_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.users.services.management.find_duplicate",
        AsyncMock(return_value=managed_user()),
    )
    with pytest.raises(HTTPException) as error:
        await create_user(
            AsyncMock(),
            user_form(
                uuid.uuid4(),
                email="person@example.com",
                username="person",
                first_name="Test",
                last_name="Person",
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_create_user_rejects_invalid_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.modules.users.services.management.find_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.get_role", AsyncMock(return_value=None)
    )
    with pytest.raises(HTTPException) as error:
        await create_user(
            AsyncMock(),
            user_form(
                uuid.uuid4(),
                username="new-user",
                first_name="New",
                last_name="User",
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )
    assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_get_user_returns_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=None),
    )
    with pytest.raises(HTTPException) as error:
        await get_user(AsyncMock(), uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("new_status", [UserStatus.ACTIVE, UserStatus.DEACTIVATED])
async def test_activate_and_deactivate_user(
    new_status: UserStatus, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = managed_user(UserStatus.PENDING)
    current = managed_user()
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=target),
    )

    result = await set_user_status(session, target.id, new_status, current)

    assert result.status == new_status
    session.commit.assert_awaited_once()
    if new_status == UserStatus.DEACTIVATED:
        session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_resend_invitation_does_not_return_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = managed_user(UserStatus.PENDING)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=target),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management._issue_account_link",
        AsyncMock(
            return_value=AccessLinkRead(purpose="INVITATION", sent_to=target.email)
        ),
    )
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
    )

    result = await resend_account_link(session, target.id, settings)

    assert "token" not in str(result)
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_active_user_receives_recovery_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = managed_user(UserStatus.ACTIVE)
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=target),
    )
    issue = AsyncMock(
        return_value=AccessLinkRead(purpose="RECOVERY", sent_to=target.email)
    )
    monkeypatch.setattr(
        "app.modules.users.services.management._issue_account_link", issue
    )
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
    )

    result = await resend_account_link(session, target.id, settings)

    assert result.purpose == "RECOVERY"
    assert issue.await_args.args[2] == "RECOVERY"


@pytest.mark.asyncio
async def test_deactivated_user_cannot_receive_access_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = managed_user(UserStatus.DEACTIVATED)
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=target),
    )
    with pytest.raises(HTTPException) as error:
        await resend_account_link(
            AsyncMock(),
            target.id,
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )
    assert error.value.status_code == 409
