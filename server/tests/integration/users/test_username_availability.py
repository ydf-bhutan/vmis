import uuid
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.auth.services.security import create_access_token
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.schemas import VolunteerRegister
from app.modules.users.services import volunteers

pytestmark = pytest.mark.asyncio
PATH = "/api/v1/me/account/username-availability"


@pytest_asyncio.fixture
async def identities(db_session):
    role = Role(
        code=f"USERNAME_{uuid.uuid4().hex}", name=f"Username editor {uuid.uuid4()}"
    )
    permission = await db_session.scalar(
        select(Permission).where(Permission.code == "profile.update")
    )
    if permission is None:
        permission = Permission(
            code="profile.update", name="Edit profile", module="profile"
        )
        db_session.add(permission)
    users = [
        User(
            email=f"{uuid.uuid4().hex}@example.com",
            username=f"person.{uuid.uuid4().hex}",
            password_hash="unused",
            status=UserStatus.ACTIVE,
            email_verified_at=datetime.now(UTC),
        )
        for _ in range(2)
    ]
    db_session.add_all([role, *users])
    await db_session.flush()
    db_session.add(RolePermission(role_id=role.id, permission_id=permission.id))
    for user in users:
        db_session.add(UserRole(user_id=user.id, role_id=role.id))
        db_session.add(UserProfile(user_id=user.id, first_name="Pema"))
    await db_session.commit()
    return users


async def test_availability_and_save_use_the_same_case_insensitive_claim(
    api_client, identities, db_session
):
    owner, other = identities
    headers = {
        "Authorization": "Bearer " + create_access_token(owner.id, get_settings())
    }
    for candidate, available in [
        (owner.username.upper(), True),
        (other.username.upper(), False),
        ("available." + uuid.uuid4().hex, True),
    ]:
        response = await api_client.post(
            PATH, json={"username": candidate}, headers=headers
        )
        assert response.status_code == 200, response.text
        assert "no-store" in response.headers["cache-control"]
        assert response.json()["data"] == {
            "username": candidate.lower(),
            "available": available,
        }
    saved = await api_client.patch(
        "/api/v1/me/account", json={"username": other.username.upper()}, headers=headers
    )
    assert (
        saved.status_code == 409 and saved.json()["detail"]["code"] == "USERNAME_TAKEN"
    )


async def test_availability_is_authenticated_and_validates_before_query(
    api_client, identities
):
    owner, _ = identities
    headers = {
        "Authorization": "Bearer " + create_access_token(owner.id, get_settings())
    }
    assert (await api_client.post(PATH, json={"username": "sample"})).status_code == 401
    for candidate in ["ab", "a" * 101, "with space", "<html>"]:
        assert (
            await api_client.post(PATH, json={"username": candidate}, headers=headers)
        ).status_code == 422
    assert (
        await api_client.post(
            PATH,
            json={"username": "sample", "exclude_user_id": str(uuid.uuid4())},
            headers=headers,
        )
    ).status_code == 422


async def test_deleted_username_is_available_and_unprivileged_account_cannot_probe(
    api_client, identities, db_session
):
    owner, other = identities
    owner_headers = {
        "Authorization": "Bearer " + create_access_token(owner.id, get_settings())
    }
    candidate = other.username
    other.status = UserStatus.DEACTIVATED
    other.deleted_at = datetime.now(UTC)
    other.deleted_by_user_id = owner.id
    other.deletion_reason = "Synthetic retained deletion"
    restricted = User(
        email=f"{uuid.uuid4().hex}@example.com",
        username=uuid.uuid4().hex,
        password_hash="unused",
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
    )
    db_session.add(restricted)
    await db_session.commit()
    response = await api_client.post(
        PATH, json={"username": candidate}, headers=owner_headers
    )
    assert response.json()["data"]["available"] is True
    restricted_headers = {
        "Authorization": "Bearer " + create_access_token(restricted.id, get_settings())
    }
    assert (
        await api_client.post(
            PATH, json={"username": candidate}, headers=restricted_headers
        )
    ).status_code == 403


async def test_username_lookup_uses_the_existing_partial_unique_index(db_session):
    # Small fixture tables normally favor a sequential scan; disable it to prove
    # that this precise predicate can use the production case-insensitive index.
    from sqlalchemy import text

    await db_session.execute(text("SET LOCAL enable_seqscan = off"))
    plan = await db_session.execute(
        text(
            "EXPLAIN SELECT EXISTS (SELECT 1 FROM users WHERE deleted_at IS NULL AND lower(username) = :username AND id <> :owner)"
        ),
        {"username": "synthetic.unknown", "owner": uuid.uuid4()},
    )
    assert "uq_users_username_lower" in " ".join(row[0] for row in plan)


@pytest.mark.parametrize("applicant", [False, True])
async def test_registration_recovers_from_a_real_generated_username_conflict(
    identities, db_session, monkeypatch, applicant
):
    from unittest.mock import Mock

    owner, _ = identities
    role_code = "APPLICANT" if applicant else "VOLUNTEER"
    role = await db_session.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        role = Role(code=role_code, name=role_code.title())
        db_session.add(role)
        await db_session.commit()
    expected = "pema.dorji." + uuid.uuid4().hex[:12]
    generator = Mock(side_effect=[owner.username, expected])
    monkeypatch.setattr(volunteers, "generated_username", generator)
    register = (
        volunteers.register_applicant if applicant else volunteers.register_volunteer
    )
    account = await register(
        db_session,
        VolunteerRegister(
            email=f"{uuid.uuid4().hex}@example.com",
            first_name="Pema",
            last_name="Dorji",
            password="synthetic-long-password",
        ),
    )
    assert account.username == expected
    assert generator.call_count == 2
