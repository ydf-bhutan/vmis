"""Re-registration creates a separate identity without reviving retained accounts."""

import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.modules.auth.services.auth import (
    rotate_refresh,
    set_password_from_account_token,
)
from app.modules.onboarding.services.email_verification import token_for
from app.modules.organizations.models import OrganizationMembership
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import find_user_by_cid
from tests.support import onboarding as flows
from tests.support.deletion import credentials, remove

pytestmark = flows.pytestmark


async def test_deleted_user_registers_again_without_inheriting_history_or_credentials(
    deletion,
):
    endpoint = "/auth/register"
    w = deletion
    db = w["db"]
    original_id = w["users"]["volunteer"]
    original = await db.get(User, original_id)
    email, username = original.email, original.username
    await credentials(w)
    org = await flows.organization(w)
    membership = await flows.member(w, org["id"])
    await remove(w)

    payload = {
        "email": email.upper(),
        "username": username.upper(),
        "password": "new-registration-password-123",
        "first_name": "New registration",
    }
    registered = await flows.call(
        w, "POST", endpoint, payload, as_user="anonymous", expected=201
    )
    new_id = uuid.UUID(registered["id"])
    assert new_id != original_id
    assert registered["email"] == email.lower()
    assert registered["username"] == username.lower()
    new_user = await db.get(User, new_id)
    assert new_user.deleted_at is None and new_user.status == UserStatus.ACTIVE
    assert new_user.email_verified_at is None
    assert (await db.get(UserProfile, new_id)).first_name == "New registration"
    assert (await db.get(UserProfile, new_id)).date_of_birth is None
    assert set(
        await db.scalars(
            select(Role.code).join(UserRole).where(UserRole.user_id == new_id)
        )
    ) == {"USER"}
    assert new_user.volunteer_enrolled_at is None
    assert not await db.scalar(
        select(OrganizationMembership.id).where(
            OrganizationMembership.user_id == new_id
        )
    )
    assert (await db.get(User, original_id, populate_existing=True)).deleted_at
    assert await db.get(UserProfile, original_id)
    assert await db.get(OrganizationMembership, uuid.UUID(membership["id"]))
    # A delayed retry against the old UUID cannot delete the replacement account.
    await remove(w)
    assert (await db.get(User, new_id, populate_existing=True)).deleted_at is None

    await flows.call(w, "GET", "/auth/me", as_user="volunteer", expected=401)
    for action, token in [
        (rotate_refresh, "user-delete-test-refresh"),
        (set_password_from_account_token, "user-delete-test-action"),
    ]:
        with pytest.raises(HTTPException):
            if action is rotate_refresh:
                await action(db, token, w["settings"])
            else:
                await action(db, token, "replacement-password-123")
    await flows.call(
        w,
        "POST",
        "/auth/login",
        {"email": email, "password": "location-test-password-123"},
        as_user="anonymous",
        expected=401,
    )
    await flows.call(
        w,
        "POST",
        "/auth/login",
        {"email": email, "password": payload["password"]},
        as_user="anonymous",
        expected=403,
    )
    verification = await flows.call(
        w,
        "POST",
        "/auth/email-verification/session",
        {"email": email, "password": payload["password"]},
        as_user="anonymous",
    )
    verification_headers = {
        "Authorization": f"Bearer {verification['verification_token']}"
    }
    challenge_id = verification["challenge"]["verification_id"]
    verified = await w["client"].post(
        "/api/v1/auth/email-verification/confirm",
        headers=verification_headers,
        json={
            "verification_id": challenge_id,
            "code": token_for(uuid.UUID(challenge_id), w["settings"]),
        },
    )
    assert verified.status_code == 200
    login = await flows.call(
        w,
        "POST",
        "/auth/login",
        {"email": email, "password": payload["password"]},
        as_user="anonymous",
    )
    response = await w["client"].get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {login['access_token']}"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["id"] == str(new_id)
    # Once reclaimed, live uniqueness applies to either identity independently.
    for duplicate in [
        payload,
        {**payload, "username": "different-username"},
        {**payload, "email": "different@example.com"},
    ]:
        await flows.call(
            w, "POST", endpoint, duplicate, as_user="anonymous", expected=409
        )


@pytest.mark.parametrize(
    "account_status", [UserStatus.PENDING, UserStatus.SUSPENDED, UserStatus.DEACTIVATED]
)
async def test_undeleted_accounts_keep_their_identifiers_reserved(
    deletion, account_status
):
    w = deletion
    user = await w["db"].get(User, w["users"]["volunteer"])
    user.status = account_status
    await w["db"].commit()
    await flows.call(
        w,
        "POST",
        "/auth/register",
        {
            "email": user.email,
            "username": user.username,
            "password": "registration-password-123",
            "first_name": "Blocked",
        },
        as_user="anonymous",
        expected=409,
    )


async def test_deleting_an_account_releases_its_cid_for_a_new_registration(deletion):
    w = deletion
    db = w["db"]
    original_id = w["users"]["volunteer"]
    original = await db.get(User, original_id)
    email, cid = original.email, "11223344556"
    profile = await db.get(UserProfile, original_id)
    if profile is None:
        profile = UserProfile(user_id=original_id, first_name="Original")
        db.add(profile)
    profile.cid, profile.cid_status = cid, "HAS_CID"
    await db.commit()
    await remove(w)

    retained = await db.get(UserProfile, original_id, populate_existing=True)
    assert retained is not None and retained.cid is None
    assert retained.cid_status is None
    registered = await flows.call(
        w,
        "POST",
        "/auth/register",
        {
            "email": email,
            "password": "registration-password-123",
            "first_name": "Returning",
        },
        as_user="anonymous",
        expected=201,
    )
    new_id = uuid.UUID(registered["id"])
    assert await find_user_by_cid(db, cid, exclude_user_id=new_id) is None
    replacement = await db.get(UserProfile, new_id)
    replacement.cid, replacement.cid_status = cid, "HAS_CID"
    await db.commit()
    # The CID still cannot be held by two profiles at once.
    with pytest.raises(IntegrityError, match="uq_user_profiles_cid"):
        async with db.begin_nested():
            retained.cid, retained.cid_status = cid, "HAS_CID"
            await db.flush()


@pytest.mark.parametrize("field", ["email", "username"])
async def test_database_rejects_case_insensitive_live_duplicates_after_reuse(
    deletion, field
):
    w = deletion
    db = w["db"]
    original = await db.get(User, w["users"]["volunteer"])
    email, username = original.email, original.username
    await remove(w)
    await flows.call(
        w,
        "POST",
        "/auth/register",
        {
            "email": email,
            "username": username,
            "password": "registration-password-123",
            "first_name": "Replacement",
        },
        as_user="anonymous",
        expected=201,
    )
    values = {
        "email": f"unique-{uuid.uuid4().hex}@example.com",
        "username": uuid.uuid4().hex,
    }
    values[field] = {"email": email, "username": username}[field].upper()
    with pytest.raises(IntegrityError, match=f"uq_users_{field}_lower"):
        async with db.begin_nested():
            db.add(User(**values, password_hash="unused", status=UserStatus.ACTIVE))
            await db.flush()
