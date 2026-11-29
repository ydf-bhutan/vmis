import uuid

import pytest
import pytest_asyncio
from sqlalchemy import func, select

from app.modules.auth.services.security import hash_password
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile
from tests.support.auth import PASSWORD, bearer, sign_in
from tests.support.factories import make_user

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize("phone", ["+97511111111", "+9751712345", "+99917123456"])
async def test_registration_rejects_invalid_country_numbers_before_creating_account(
    api_client, db_session, phone
):
    users_before = await db_session.scalar(select(func.count()).select_from(User))
    response = await api_client.post(
        "/api/v1/auth/register",
        json={
            "email": "phone@example.com",
            "username": "phone-person",
            "password": PASSWORD,
            "first_name": "Synthetic",
            "phone": phone,
        },
    )
    assert response.status_code == 422
    assert any(error["loc"] == ["body", "phone"] for error in response.json()["detail"])
    assert (
        await db_session.scalar(select(func.count()).select_from(User)) == users_before
    )


@pytest_asyncio.fixture
async def phone_account(db_session):
    user = make_user(password_hash=hash_password(PASSWORD))
    permission = await db_session.scalar(
        select(Permission).where(Permission.code == "account.self_service")
    )
    if permission is None:
        permission = Permission(code="account.self_service", name="Manage own profile")
        db_session.add(permission)
    role = Role(
        code=f"PHONE_TEST_{uuid.uuid4().hex}",
        name=f"Phone test {uuid.uuid4().hex}",
        is_system_role=False,
    )
    db_session.add_all([user, role])
    await db_session.flush()
    db_session.add_all(
        [
            UserProfile(user_id=user.id, first_name="Synthetic"),
            UserRole(user_id=user.id, role_id=role.id),
            RolePermission(role_id=role.id, permission_id=permission.id),
        ]
    )
    await db_session.commit()
    return user


@pytest.mark.parametrize(
    "phone,expected",
    [("17 123 456", "+97517123456"), ("+91 98765 43210", "+919876543210")],
)
async def test_profile_phone_is_validated_and_persisted_as_e164(
    api_client, db_session, phone_account, phone, expected
):
    signed_in = await sign_in(api_client, phone_account)
    response = await api_client.patch(
        "/api/v1/me/profile", headers=bearer(signed_in), json={"phone": phone}
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["phone"] == expected
    profile = await db_session.get(UserProfile, phone_account.id)
    await db_session.refresh(profile)
    assert profile.phone == expected


async def test_profile_rejects_invalid_digits_without_replacing_existing_phone(
    api_client, db_session, phone_account
):
    profile = await db_session.get(UserProfile, phone_account.id)
    profile.phone = "+97517123456"
    await db_session.commit()
    signed_in = await sign_in(api_client, phone_account)
    response = await api_client.patch(
        "/api/v1/me/profile", headers=bearer(signed_in), json={"phone": "+97511111111"}
    )
    assert response.status_code == 422
    await db_session.refresh(profile)
    assert profile.phone == "+97517123456"
