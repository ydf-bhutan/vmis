import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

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


@pytest.fixture(autouse=True)
def scope_isolation(monkeypatch):
    monkeypatch.setattr(
        "app.modules.users.services.management_scope.require_write", AsyncMock()
    )
    monkeypatch.setattr(
        "app.modules.users.services.management.get_user_permission_codes",
        AsyncMock(return_value=set()),
    )
    # Its queries are covered against PostgreSQL in test_administrator_guard.py.
    monkeypatch.setattr(
        "app.modules.users.services.management.require_another_administrator",
        AsyncMock(),
    )


def managed_user_create_fields() -> dict[str, object]:
    return {"email": "new@example.com", "first_name": "New", "last_name": "User"}


def managed_user(status: UserStatus = UserStatus.ACTIVE) -> User:
    now = datetime.now(UTC)
    role = Role(
        id=uuid.uuid4(),
        code="USER",
        name="User",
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


def test_managed_user_uses_full_name_instead_of_split_names() -> None:
    user = managed_user()
    user.profile.full_name = "Test Person"

    result = managed_user_read(user)

    assert result.full_name == "Test Person"
    assert result.username == user.username
    assert result.first_name == user.profile.first_name
    assert "reason_for_joining" not in result.model_dump()


@pytest.mark.asyncio
async def test_get_user_does_not_expose_programme_fields(monkeypatch):
    user = managed_user()
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=user),
    )
    result = await get_user(AsyncMock(), user.id)
    assert not {"motivation", "qualification", "organization"}.intersection(
        result.model_dump()
    )


@pytest.mark.parametrize(
    "field",
    ["first_name", "email", "role_id"],
)
def test_invitation_requires_every_starred_field(field: str) -> None:
    values = {**managed_user_create_fields(), "role_id": uuid.uuid4()}
    values.pop(field)

    with pytest.raises(ValidationError):
        ManagedUserCreate(**values)


@pytest.mark.parametrize(
    "removed_field",
    ["qualification", "volunteer_term", "organization", "reason_for_joining"],
)
def test_invitation_rejects_removed_fields(removed_field: str) -> None:
    values = {
        **managed_user_create_fields(),
        "role_id": uuid.uuid4(),
        removed_field: "should not be accepted",
    }

    with pytest.raises(ValidationError):
        ManagedUserCreate(**values)


def test_invitation_rejects_invalid_phone() -> None:
    values = {
        **managed_user_create_fields(),
        "phone": "not-a-phone",
        "role_id": uuid.uuid4(),
    }

    with pytest.raises(ValidationError):
        ManagedUserCreate(**values)


@pytest.mark.asyncio
async def test_create_user_sends_invitation(monkeypatch: pytest.MonkeyPatch) -> None:
    capture = AsyncMock()
    monkeypatch.setattr("app.modules.users.services.management.capture", capture)
    role = Role(
        id=uuid.uuid4(),
        code="USER",
        name="User",
        is_system_role=True,
        is_active=True,
    )
    current = managed_user()
    session = AsyncMock()
    session.add = lambda row: None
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
            role_id=role.id,
            **managed_user_create_fields(),
        ),
        current,
        settings,
    )

    assert result.status == UserStatus.PENDING
    assert result.roles[0].code == "USER"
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
        role_id=role_id,
        **managed_user_create_fields(),
    )

    response = await post_user(data, current, current, AsyncMock(), settings)

    assert response.message == "User created and invitation queued successfully"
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
                role_id=uuid.uuid4(),
                **{**managed_user_create_fields(), "email": "person@example.com"},
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )
    assert error.value.status_code == 409
    assert error.value.detail == "Email or username already registered"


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
                role_id=uuid.uuid4(),
                **managed_user_create_fields(),
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )
    assert error.value.status_code == 422
    assert error.value.detail == "Selected role is unavailable"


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
                role_id=role.id,
                **{
                    **managed_user_create_fields(),
                    "email": "inactive-role@example.com",
                    "first_name": "Inactive",
                },
            ),
            managed_user(),
            Settings(
                database_url="postgresql+asyncpg://test:test@localhost/test",
                jwt_secret_key="test-secret-that-is-longer-than-32-characters",
            ),
        )

    assert error.value.status_code == 422
    assert error.value.detail == ("Selected role is unavailable")


@pytest.mark.asyncio
async def test_update_user_updates_profile_and_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    capture = AsyncMock()
    monkeypatch.setattr("app.modules.users.services.management.capture", capture)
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
    session.scalar.return_value = target.roles[0]
    session.add = lambda row: None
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

    tell = AsyncMock()
    monkeypatch.setattr(
        "app.modules.users.services.management._tell_role_changed", tell
    )

    result = await update_user(
        session,
        target.id,
        ManagedUserUpdate(
            role_id=replacement_role.id,
            **{
                **managed_user_create_fields(),
                "email": "updated@example.com",
                "first_name": "Updated",
                "last_name": "Person",
            },
        ),
        current,
        Settings(_env_file=None),
    )

    tell.assert_awaited_once_with(session, target, replacement_role)
    assert result.email == "updated@example.com"
    assert capture.await_args.kwargs["changes"]["after"]["email"] == result.email
    assert result.full_name == "Updated Person"
    assert "qualification" not in result.model_dump()
    assert [role.id for role in result.roles] == [replacement_role.id]
    session.commit.assert_awaited_once()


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
                role_id=replacement_role.id,
                **{
                    **managed_user_create_fields(),
                    "email": admin.email,
                    "first_name": "Admin",
                },
            ),
            admin,
            Settings(_env_file=None),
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
    capture = AsyncMock()
    monkeypatch.setattr("app.modules.users.services.management.capture", capture)
    target = managed_user(UserStatus.PENDING)
    current = managed_user()
    session = AsyncMock()
    session.add = lambda row: None
    monkeypatch.setattr(
        "app.modules.users.services.management.get_managed_user",
        AsyncMock(return_value=target),
    )

    result = await set_user_status(session, target.id, new_status, current)
    assert capture.await_args.kwargs["changes"] == {
        "before": {"status": "PENDING"},
        "after": {"status": new_status.value},
    }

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
    session.add = lambda row: None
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
    session.add = lambda row: None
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
