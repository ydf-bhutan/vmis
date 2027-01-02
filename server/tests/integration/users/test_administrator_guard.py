"""VMIS always keeps an administrator who can sign in."""

from datetime import timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select, update

from app.modules.onboarding.services.common import now
from app.modules.permissions.models import Permission
from app.modules.roles.defaults import ADMIN_REQUIRED_PERMISSIONS
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserStatus
from tests.support import onboarding as flows

api = flows.api
files_api = flows.files_api
workflow = flows.workflow
pytestmark = flows.pytestmark

PASSWORD = "location-test-password-123"


async def role_named(w, code):
    return await w["db"].scalar(select(Role).where(Role.code == code))


async def make_administrator(w, name):
    await assign_account_role(w["db"], w["users"][name], await role_named(w, "ADMIN"))
    await w["db"].commit()


@pytest_asyncio.fixture
async def guard(workflow):
    """Only `admin` can administer VMIS, whatever else the database holds."""
    w = workflow
    admin = await role_named(w, "ADMIN")
    others = await w["db"].scalars(
        select(UserRole.user_id).where(
            UserRole.role_id == admin.id, UserRole.user_id != w["users"]["admin"]
        )
    )
    await w["db"].execute(
        update(User)
        .where(User.id.in_(others.all()))
        .values(status=UserStatus.DEACTIVATED)
    )
    await w["db"].commit()
    return w


async def delete_own(w, as_user="admin", expected=200):
    return await flows.call(
        w,
        "POST",
        "/me/account/delete",
        {"current_password": PASSWORD},
        as_user=as_user,
        expected=expected,
    )


async def account(w, name):
    return await w["db"].get(User, w["users"][name], populate_existing=True)


async def edit(w, name, *, as_user="admin", expected=200, **changes):
    user = await account(w, name)
    body = {
        "email": user.email,
        "username": user.username,
        "first_name": "Synthetic",
        "last_name": "Person",
        **changes,
    }
    return await flows.call(
        w, "PUT", f"/users/{user.id}", body, as_user=as_user, expected=expected
    )


async def only_administrator(w, name="admin"):
    settings = await flows.call(w, "GET", "/me/account", as_user=name)
    return settings["is_only_administrator"]


async def test_only_administrator_cannot_delete_their_account(guard):
    w = guard
    assert await only_administrator(w) is True
    refused = await delete_own(w, expected=409)
    assert "Add another administrator before deleting" in refused["detail"]
    kept = await account(w, "admin")
    assert kept.deleted_at is None and kept.status == UserStatus.ACTIVE

    await make_administrator(w, "applicant")
    assert await only_administrator(w) is False
    await delete_own(w)
    assert (await account(w, "admin")).deleted_at is not None

    # The remaining administrator is now the only one.
    assert await only_administrator(w, "applicant") is True
    await delete_own(w, "applicant", expected=409)


async def test_people_who_are_not_administrators_are_unaffected(guard):
    assert await only_administrator(guard, "applicant") is False
    await delete_own(guard, "applicant")


@pytest.mark.parametrize(
    "change",
    [
        {"status": UserStatus.PENDING},
        {"status": UserStatus.DEACTIVATED},
        {"status": UserStatus.SUSPENDED},
        {"email_verified_at": None},
        "expired",
    ],
    ids=["invited", "deactivated", "suspended", "unverified", "expired"],
)
async def test_an_administrator_who_cannot_sign_in_does_not_count(guard, change):
    w = guard
    await make_administrator(w, "applicant")
    target = w["users"]["applicant"]
    statement = (
        update(UserRole)
        .where(UserRole.user_id == target)
        .values(expires_at=now() - timedelta(minutes=1))
        if change == "expired"
        else update(User).where(User.id == target).values(**change)
    )
    await w["db"].execute(statement)
    await w["db"].commit()
    assert await only_administrator(w) is True
    await delete_own(w, expected=409)


async def test_administrators_cannot_step_down_or_deactivate_themselves(guard):
    w = guard
    admin = w["users"]["admin"]
    await make_administrator(w, "applicant")
    user_role = str((await role_named(w, "USER")).id)
    await edit(w, "admin", role_id=user_role, expected=409)
    await flows.call(w, "POST", f"/users/{admin}/deactivate", expected=409)
    await flows.call(
        w, "PATCH", f"/users/{admin}/status", {"status": "DEACTIVATED"}, expected=409
    )
    # Another administrator can do both.
    await edit(w, "applicant", role_id=user_role)
    await make_administrator(w, "applicant")
    await flows.call(w, "POST", f"/users/{w['users']['applicant']}/deactivate")


async def test_only_administrator_cannot_replace_their_email(guard):
    """The new address starts unverified, so a typing mistake would lock everyone out."""
    w = guard
    before = (await account(w, "admin")).email
    refused = await edit(w, "admin", email="mistyped@example.com", expected=409)
    assert "changing this email address" in refused["detail"]
    kept = await account(w, "admin")
    assert kept.email == before and kept.email_verified_at is not None
    # Other details stay editable.
    await edit(w, "admin", username="renamed-admin")

    await make_administrator(w, "applicant")
    await edit(w, "admin", email="new-address@example.com")


async def role_state(w, code="ADMIN"):
    role = await role_named(w, code)
    return await flows.call(w, "GET", f"/roles/{role.id}")


async def save_permissions(w, codes, *, code="ADMIN", expected=200):
    ids = await w["db"].scalars(select(Permission.id).where(Permission.code.in_(codes)))
    role = await role_named(w, code)
    return await flows.call(
        w,
        "PUT",
        f"/roles/{role.id}/permissions",
        {"permission_ids": [str(item) for item in ids]},
        expected=expected,
    )


@pytest.mark.parametrize("code", sorted(ADMIN_REQUIRED_PERMISSIONS))
async def test_administrator_role_keeps_each_critical_permission(guard, code):
    held = set((await role_state(guard))["permissions"])
    refused = await save_permissions(guard, held - {code}, expected=409)
    assert "The Administrator role must keep" in refused["detail"]
    assert set((await role_state(guard))["permissions"]) == held


async def test_other_administrator_permissions_stay_optional(guard):
    w = guard
    role = await role_state(w)
    assert set(role["required_permissions"]) == ADMIN_REQUIRED_PERMISSIONS
    saved = await save_permissions(w, set(role["permissions"]) - {"vimo.use"})
    assert "vimo.use" not in saved["permissions"]
    await save_permissions(w, ADMIN_REQUIRED_PERMISSIONS)
    # With only the critical ones left, everything else can be put back.
    restored = await save_permissions(w, set(role["permissions"]))
    assert restored["permissions"] == role["permissions"]
    assert (await role_state(w, "USER"))["required_permissions"] == []


async def test_a_critical_permission_already_missing_does_not_block_saving(guard):
    w = guard
    await flows.set_permission(w, "ADMIN", "audit.review", False)
    w["db"].expire_all()
    role = await role_state(w)
    assert "audit.review" not in role["required_permissions"]
    await save_permissions(w, set(role["permissions"]) - {"vimo.use"})
    await save_permissions(w, set(role["permissions"]) | {"audit.review"})
    assert "audit.review" in (await role_state(w))["required_permissions"]
