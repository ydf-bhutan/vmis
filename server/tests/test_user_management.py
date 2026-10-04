import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.routers.management import post_user
from app.modules.users.schemas import (
    AccessLinkRead,
    ManagedUserCreate,
    ManagedUserUpdate,
)
from app.modules.users.services.management import (
    create_user,
    get_user,
    managed_user_read,
    resend_account_link,
    set_user_status,
    update_user,
)


def managed_user_write_fields() -> dict[str, str]:
    return {
        "qualification": "College Degree/Diploma",
        "country": "Bhutan",
        "volunteer_term": "1 Year",
        "dzongkhag": "Sarpang",
        "gewog": "Samtenling",
        "village": "Samtenthang",
        "reason_for_joining": "I want to support my community.",
    }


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
        ManagedUserCreate(
            email="new@example.com",
            username="new-user",
            first_name="New",
            last_name="User",
            role_id=role.id,
            **managed_user_write_fields(),
        ),
        current,
        settings,
    )

    assert result.status == UserStatus.PENDING
    assert result.roles[0].code == "COORDINATOR"
    issue.assert_awaited_once()
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_post_user_returns_created_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    role_id = uuid.uuid4()
    current = managed_user()
    created = managed_user(UserStatus.PENDING)
    create = AsyncMock(return_value=managed_user_read(created))
    monkeypatch.setattr("app.modules.users.routers.management.create_user", create)
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
    )
    data = ManagedUserCreate(
        email="new@example.com",
        username="new-user",
        first_name="New",
        last_name="User",
        role_id=role_id,
        **managed_user_write_fields(),
    )

    response = await post_user(data, current, current, AsyncMock(), settings)

    assert response.message == "User created and invitation sent successfully"
    assert response.data.email == created.email
    create.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_user_rejects_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.users.services.management.find_duplicate",
        AsyncMock(return_value=managed_user()),
    )
    with pytest.raises(HTTPException) as error:
        await create_user(
            AsyncMock(),
            ManagedUserCreate(
                email="person@example.com",
                username="person",
                first_name="Test",
                last_name="Person",
                role_id=uuid.uuid4(),
                **managed_user_write_fields(),
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )
    assert error.value.status_code == 409
    assert error.value.detail == "Email and username already registered"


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
            ManagedUserCreate(
                email="new@example.com",
                username="new-user",
                first_name="New",
                last_name="User",
                role_id=uuid.uuid4(),
                **managed_user_write_fields(),
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )
    assert error.value.status_code == 422
    assert error.value.detail == "Role ID does not exist"


@pytest.mark.asyncio
async def test_create_user_rejects_inactive_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    role = Role(
        id=uuid.uuid4(),
        code="Y_VIA_VOLUNTEER",
        name="Y-VIA Volunteer",
        is_system_role=False,
        is_active=False,
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.find_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.get_role", AsyncMock(return_value=role)
    )

    with pytest.raises(HTTPException) as error:
        await create_user(
            AsyncMock(),
            ManagedUserCreate(
                email="inactive-role@example.com",
                username="inactive-role",
                first_name="Inactive",
                last_name="Role",
                role_id=role.id,
                **managed_user_write_fields(),
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )

    assert error.value.status_code == 422
    assert error.value.detail == (
        "Selected role is inactive; activate it before assigning users"
    )


@pytest.mark.asyncio
async def test_update_user_updates_profile_and_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = managed_user()
    current = managed_user()
    replacement_role = Role(
        id=uuid.uuid4(),
        code="SCHOOL_COORDINATOR",
        name="School Coordinator",
        is_system_role=False,
        is_active=True,
    )
    session = AsyncMock()
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=target),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.find_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.get_role",
        AsyncMock(return_value=replacement_role),
    )

    result = await update_user(
        session,
        target.id,
        ManagedUserUpdate(
            email="updated@example.com",
            username="updated-user",
            first_name="Updated",
            last_name="Person",
            role_id=replacement_role.id,
            **managed_user_write_fields(),
        ),
        current,
    )

    assert result.email == "updated@example.com"
    assert result.qualification == "College Degree/Diploma"
    assert result.reason_for_joining == "I want to support my community."
    assert result.roles[0].id == replacement_role.id
    session.commit.assert_awaited_once()
    session.refresh.assert_awaited_once_with(target, attribute_names=["updated_at"])


@pytest.mark.asyncio
async def test_admin_cannot_replace_own_admin_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = managed_user()
    admin.roles[0].role.code = "ADMIN"
    replacement_role = Role(
        id=uuid.uuid4(),
        code="VOLUNTEER",
        name="Volunteer",
        is_system_role=True,
        is_active=True,
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=admin),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.find_duplicate",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.get_role",
        AsyncMock(return_value=replacement_role),
    )

    with pytest.raises(HTTPException) as error:
        await update_user(
            AsyncMock(),
            admin.id,
            ManagedUserUpdate(
                email=admin.email,
                username=admin.username,
                first_name="Admin",
                last_name="User",
                role_id=replacement_role.id,
                **managed_user_write_fields(),
            ),
            admin,
        )

    assert error.value.status_code == 409
    assert error.value.detail == "You cannot remove your own administrator role"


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
